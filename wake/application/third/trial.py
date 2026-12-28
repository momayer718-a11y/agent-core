"""Host timing, including two deliberately unsafe control methods."""
from contextlib import closing
from multiprocessing import Pipe
from commit import _append, _locked, check, connect, issue, submit, transaction
from rig import ensure, setup, snapshot


class Abort(Exception):
    pass


def channel_reply(verdict, drop):
    # Never give the caller an outcome through another route.
    reader, sender = Pipe(duplex=False)
    with reader, sender:
        if not drop:
            sender.send(verdict)
        sender.close()
        try:
            return reader.recv()
        except EOFError:
            return None


def deliver(db, ticket, method, late, fault, receive, retry, log):
    reads = []
    db.set_trace_callback(lambda sql: reads.append(sql) if sql.startswith("SELECT ") else None)
    if method == "split":
        with transaction(db):
            prior = check(db, ticket)
        log.append(["split", prior])
    elif method == "old":
        prior = "W"
        log.append(["cached"])
    else:
        ensure(method == "tx", "unknown method")
        log.append(["defer"])
    ensure(not db.in_transaction, "late barrier held a lock")
    if not retry:
        late()

    def apply(conn, item):
        if fault == "external":
            receive(item.units)
        _append(conn, item, "self")
        if not retry and fault in ("abort", "external"):
            raise Abort()

    try:
        if method == "tx":
            if fault == "external" or (not retry and fault == "abort"):
                verdict = _locked(db, ticket, apply)
            else:
                verdict = submit(db, ticket)
        else:
            verdict = prior
            if prior == "W":
                with transaction(db, True):
                    apply(db, ticket)
    except Abort:
        verdict = "rollback"
    ensure(not db.in_transaction, "reply inside transaction")
    drop = not retry and fault in ("lost", "abort", "external")
    reply = channel_reply(verdict, drop)
    log.append(["result", verdict, reply, len(reads)])
    db.set_trace_callback(None)
    return reply


def run(root, method, start, actions, request):
    early, late, fault, post, recovery = actions
    setup(root, start, fault)
    log = []
    serial = 0

    def barrier(stage, payload):
        nonlocal serial
        result = request(root, stage, payload)
        serial += 1
        log.append([stage, serial, *result])

    with closing(connect(root / "local")) as db:
        ticket = issue(db, "a")
        log.append(["ticket", ticket.revision, ticket.units, ticket.generation])
        barrier("E", early)

        def attempt(conn, retry):
            return deliver(conn, ticket, method, lambda: barrier("L", late), fault,
                           lambda n: barrier("receive", n), retry, log)

        reply = attempt(db, False)
    barrier("P", post)
    if reply is None:
        ensure(recovery in {"retry", "query", "blind"}, "missing recovery")
        if recovery == "blind":
            log.append(["blind", "U"])
        else:
            with closing(connect(root / "local")) as reopened:
                if recovery == "retry":
                    log.append(["retry"])
                    ensure(attempt(reopened, True) is not None, "retry response")
                else:
                    matches = reopened.execute(
                        "SELECT count(*) FROM effects WHERE actor='self' AND target=? "
                        "AND revision=? AND units=? AND generation=?",
                        (ticket.target, ticket.revision, ticket.units, ticket.generation)
                    ).fetchone()[0]
                    log.append(["query", "Q" if matches == 1 else "U"])
    else:
        ensure(recovery == "-", "unbudgeted recovery")
    state = snapshot(root)
    ensure(snapshot(root) == state, "reopen changed")
    return dict(method=method, initial=start, actions=actions, log=log, final=state)
