"""One shared scan, per-subject decisions, fork/join and resumable coverage.

Everything here is a trusted, local simulation of finite equality, including
the authority to extend a scan. No live action or semantic judgment.
"""

import json
from collections import Counter
from dataclasses import asdict, replace
from tempfile import TemporaryDirectory

from agent_core import Store, dump, sha
from frontiers.compiler.study import Request, Source, answer, oracle, scan
from frontiers.context_os import Snapshot
from frontiers.inference import Engine, Fact
from frontiers.inference import Rule as Implication
from frontiers.kernel.program import pulse
from frontiers.kernel.runtime import Kernel, Rule

RULES = {
    "root": Rule(
        "director",
        permits=("search", "admit", "qc"),
        required=("search",),
        replay_prefix=True,
    ),
    "search": Rule("lookup", ("object", "action", "snapshot", "ceiling")),
    "admit": Rule(
        "reader-a",
        ("admit",),
        permits=("inventory",),
        required=("inventory",),
        replay_prefix=True,
    ),
    "qc": Rule(
        "reader-b",
        ("qc",),
        permits=("inventory",),
        required=("inventory",),
        replay_prefix=True,
    ),
    "inventory": Rule("clerk", ("stock",)),
}
ALLOW = {r.role: r.fields for r in RULES.values()}


def decide(read, _):
    match = read("search")["state"]
    if match == "found":
        return "duplicate"
    if match != "absent":
        return "review"
    left, right = read("admit", "qc")
    e = Engine(
        [
            Fact("a", "admitted" if left else "!admitted"),
            Fact("b", "checked" if right else "!checked"),
        ],
        [Implication("ready", ("admitted", "checked"))],
    )
    e.update(add=("a", "b"))
    return "candidate" if e.verdict("ready") == "supported" else "review"


def work(name, packet):
    if name == "root":
        return pulse(decide, packet)
    if name == "inventory":
        return {"answer": packet["context"]["stock"] == "available"}
    if name in ("admit", "qc"):
        return pulse(
            lambda read, context: read("inventory") and context[name] == "ok", packet
        )
    raise ValueError(name)


def request(key, context):
    return Request(
        key,
        (int(context["object"]), int(context["action"])),
        "lab",
        context["snapshot"],
        "shared",
    )


def proof(q, end, pages, witness=None):
    # Proof of an existential predicate needs a witness. Proof of its
    # negation needs coverage of the entire named snapshot.
    result = answer(q, witness, complete=end == pages)
    return {**asdict(result), "covered": witness[0] + 1 if witness else end}


def run(store, source, batch):
    def verify(name, packet, value):
        if name == "search":
            context = packet["context"]
            q = request(batch, context)
            end = int(context["ceiling"])
            count = len(source.pages)
            if (
                q.snapshot != source.snapshot
                or source.tenant != q.tenant
                or sha(source.pages) != q.snapshot
                or not 0 <= end <= count
            ):
                return False
            # Independent exhaustive oracle for tests only. Charge it separately.
            # Never consult a row beyond the contracted range for an answer.
            prefix = Source.make(source.tenant, source.pages[:end])
            hit = oracle(prefix, replace(q, snapshot=prefix.snapshot)).witness
            return dump(value) == dump(proof(q, end, count, hit))
        return dump(work(name, packet)) == dump({"answer": value})

    return Kernel(store, batch, RULES, verify, policy="pairs-v2", workers=2)


def ordinary(k):
    seen = []
    for _ in range(16):
        view = k.inspect()
        if not view["ready"] or "search" in view["ready"]:
            return seen
        turns = [k.claim(RULES[key].role, key) for key in view["ready"]]
        for t in reversed(turns):
            seen.append(t.name)
            if k.settle(t, work(t.name, t.packet)) == "review":
                raise AssertionError("invalid fixture response")
    raise AssertionError("did not quiesce")


def extend(source, queries, start, end, prior, on_reply):
    """One authorized cohort. Only extend contiguous, subject-bound unknowns.

    The host supplies prior receipts from successful settlement. The new
    range has its own snapshot and is lifted back into the parent coordinates.
    """
    if (
        not 0 <= start <= end <= len(source.pages)
        or sha(source.pages) != source.snapshot
    ):
        raise ValueError("invalid range or source")
    part = Source.make(source.tenant, source.pages[start:end])
    sliced = {}
    for key, q in queries.items():
        if (
            q.key != key
            or not q.allowed
            or q.tenant != source.tenant
            or q.snapshot != source.snapshot
            or q.scope != "shared"
        ):
            raise ValueError("wrong scope")
        if start and dump(prior.get(key)) != dump(proof(q, start, len(source.pages))):
            raise ValueError("no matching prefix")
        sliced[key] = replace(q, snapshot=part.snapshot)

    def receive(key, result, page):
        if result.subject != answer(sliced[key]).subject:
            raise AssertionError("cross-subject receipt")
        witness = result.witness
        if witness is not None:
            witness = (witness[0] + start, witness[1])
        on_reply(
            key, proof(queries[key], end, len(source.pages), witness), page + start
        )

    _, _, cost = scan(
        part, list(sliced.values()), max(1, len(sliced)), on_reply=receive
    )
    return cost


def document(key, source, end):
    i = int(key)
    x = i % 8
    return Snapshot(
        "lab",
        key,
        {
            "object": str(x),
            "action": str(100 + (x if i % 5 == 0 else (x + 1) % 8)),
            "snapshot": source.snapshot,
            "ceiling": str(end),
            "stock": "missing" if i % 7 == 0 else "available",
            "admit": "ok",
            "qc": "failed" if i % 11 == 0 else "ok",
            "prior_opinion": "private",
        },
    )


def experiment(n, ceilings):
    src = Source.make("lab", [[(i, 100 + i)] for i in range(8)])
    counts = Counter()
    prior = {}
    decisions = {}
    start = 0
    with TemporaryDirectory() as folder:
        db = Store(folder)
        for epoch, end in enumerate(ceilings):
            if not 0 <= end <= 8 or (epoch and end <= start):
                raise ValueError("expected increasing coverage")
            turns = {}
            queries = {}
            for i in range(n):
                key = str(i)
                # A previously verified witness remains decisive in the same
                # snapshot. Increase effort only for the still-open questions.
                if epoch and prior[key]["state"] == "found":
                    counts["retained"] += 1
                    continue
                k = run(db, src, key)
                changed = k.install(document(key, src, end), ALLOW, previous=epoch)
                if epoch and changed != ["root", "search"]:
                    raise AssertionError("new evidence must reopen the search")
                counts["turns"] += len(ordinary(k))
                t = k.claim("lookup", "search")
                turns[key] = t
                queries[key] = request(key, t.packet["context"])

            def on_reply(key, result, page, turns=turns, end=end):
                k = run(db, src, key)
                if k.settle(turns[key], {"answer": result}) != "accepted":
                    raise AssertionError("invalid result")
                prior[key] = result
                observed = ordinary(k)
                view = k.inspect()
                i = int(key)
                expected = (
                    "duplicate"
                    if i % 5 == 0 and i % 8 < end
                    else "review"
                    if end < 8 or i % 7 == 0 or i % 11 == 0
                    else "candidate"
                )
                if (
                    view["state"] != "proposed"
                    or view["proposal"] != expected
                    or view["held"]
                    or view["pending"]
                ):
                    raise AssertionError((key, view))
                if observed.count("inventory") != int(result["state"] == "absent"):
                    raise AssertionError("shared dependency not coalesced")
                decisions[key] = view["proposal"]
                counts["inventory"] += observed.count("inventory")
                counts["final_before_eof"] += int(
                    page < 8 and result["state"] == "found"
                )
                counts["search_checks"] += 1
                counts["turns"] += 1 + len(observed)
                # Additional individual verification cost, measured in pages.
                counts["oracle_pages"] += result["covered"]

            cost = extend(src, queries, start, end, prior, on_reply)
            counts["pages"] += cost["pages"]
            start = end
        if sum(run(db, src, k).inspect()["used"] for k in decisions) != counts["turns"]:
            raise AssertionError("charge count drift")
        counts.update(decisions.values())
        return dict(counts), decisions


def study(n=100, limit=None):
    return experiment(n, [8 if limit is None else limit])[0]


def report(n=100):
    cold, expected = experiment(n, [8])
    partial, _ = experiment(n, [4])
    resumed, results = experiment(n, [4, 8])
    if results != expected:
        raise AssertionError("partial answers became sticky")
    return {"complete": cold, "partial": partial, "extended": resumed}


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
