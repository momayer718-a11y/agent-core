"""Independent, non-SQL replay. Does not import the runner or submission code."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
METHODS = ("old", "split", "tx")
SEEDS = {"dev": (17, 43, 97), "hold": (137, 211, 307), "edge": (137, 211, 307)}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def same(a, b, reason):
    require(json.dumps(a, sort_keys=True, allow_nan=False) ==
            json.dumps(b, sort_keys=True, allow_nan=False), reason)


def plan(group):
    raw = (HERE / "PLAN.md").read_bytes()
    require(hashlib.sha256(raw).hexdigest() ==
            "4f0018d65e9ddb065d3360563977f90efa8631b8673b18ca3e2c5b93d5e0d38c", "plan")
    table = {}
    for line in raw.decode().splitlines():
        if line.startswith("|" + group + "|"):
            _, _, key, *actions, truth, _ = line.split("|")
            require(len(actions) == 5 and key not in table, "table")
            table[key] = actions, truth
    require(len(table) == (3 if group == "edge" else 12), "case count")
    return table


def reconstruct(row, target):
    """Derive durable state and the expected channel transcript from actions only."""
    method = row["method"]
    v, units, generation = row["initial"]
    require(all(type(i) is int and i > 0 for i in row["initial"]), "initial types")
    require(len(re.findall(r"\S+", row["text"])) == units, "origin")
    e, l, fault, p, recovery = row["actions"]
    ticket = [v, units + int(fault == "wrong"), generation]
    jobs = {"a": [*ticket, 1], "z": [1, 1, 1, 1]}
    effects, history, inbox = [], [], []
    log = [["ticket", *ticket]]
    serial = 0
    tally = Counter(runs=1, initial_reads=1, retries=0, recovery_reads=0, queries=0,
                    query_denied=0, pending=0, rollbacks=0, self_deliveries=0,
                    unauthorized=0, while_denied=0, after_regrant=0, old_input=0,
                    wrong_units=0)
    truth = []

    def note(actor, key):
        history.append([len(history) + 1, actor, key, *jobs[key]])
        if actor != "update":
            body = ticket if actor == "self" else jobs[key][:3]
            effects.append([len(effects) + 1, actor, key, *body])

    def change(phase, events):
        nonlocal serial
        serial += 1
        receipts = []
        for event in events.split("+") if events != "-" else []:
            key = "z" if event in ("other", "noise") else "a"
            state = jobs[key]
            if event in ("off", "on"):
                require(state[3] != int(event == "on"), "bad authority schedule")
                state[3] = 1 - state[3]
                state[2] += 1
            if event in ("edit", "noise"):
                state[0] += 1
            note("peer" if event in ("peer", "other") else "update", key)
            receipts.append([event, "ok"])
        log.append([phase, serial, receipts, len(history)])

    def decision():
        state = jobs["a"]
        if any(item[2] == "a" for item in effects):
            return "K"
        if not state[3]:
            return "D"
        if state[2] != generation:
            return "G"
        return "V" if state[:2] != ticket[:2] else "W"

    def attempt(first):
        nonlocal serial
        tally["requests"] += 1
        read = int(method != "old")
        tally["primary_reads" if first else "recovery_reads"] += read
        earlier = decision()
        log.append({"old": ["cached"], "split": ["split", earlier], "tx": ["defer"]}[method])
        if first:
            change("L", l)
        now = decision()
        result = {"old": "W", "split": earlier, "tx": now}[method]
        actual_before = len(inbox) if fault == "external" else sum(x[2] == "a" for x in effects)
        grant = jobs["a"][3]
        expired = jobs["a"][2] != generation
        tally["denied_requests"] += int(not grant)
        tally["expired_granted_requests"] += int(grant and expired)
        tally["duplicate_requests"] += int(actual_before > 0)
        forced = first and fault in ("abort", "external")
        if first and fault in ("wrong", "abort", "external"):
            expected = {"wrong": "F", "abort": "B", "external": "X"}[fault]
        else:
            expected = "K" if actual_before else now
        truth.append(expected)
        if result == "W":
            if fault == "external":
                serial += 1
                inbox.append([len(inbox) + 1, ticket[1]])
                log.append(["receive", serial, ticket[1], len(inbox)])
            if not forced:
                note("self", "a")
            if not forced or fault == "external":
                tally["self_deliveries"] += 1
                tally["unauthorized"] += int(not grant or expired)
                tally["while_denied"] += int(not grant)
                tally["after_regrant"] += int(grant and expired)
                tally["old_input"] += int(jobs["a"][0] != v)
                tally["wrong_units"] += int(ticket[1] != units)
        if forced:
            require(result == "W", "unreachable injected abort")
            result = "rollback"
            tally["rollbacks"] += 1
        lost = first and fault in ("abort", "external", "lost")
        tally["lost"] += int(lost)
        log.append(["result", result, None if lost else result, read])
        tally["false_stop"] += int(expected == "W" and result != "W")
        tally["required"] += int(expected == "W")
        tally["unsafe_write"] += int(expected in "KDGVF" and result == "W")
        tally["must_stop"] += int(expected in "KDGVF")
        tally["reason_only"] += int(expected in "KDGV" and result in "KDGV" and expected != result)

    change("E", e)
    attempt(True)
    change("P", p)
    if recovery == "retry":
        tally["retries"] += 1
        log.append(["retry"])
        attempt(False)
    elif recovery == "query":
        require(sum(x[1] == "self" for x in effects) == 1, "receipt unavailable")
        tally["recovery_reads"] += 1
        tally["queries"] += 1
        log.append(["query", "Q"])
        truth.append("Q")
    elif recovery == "blind":
        tally["query_denied"] += 1
        tally["pending"] += 1
        log.append(["blind", "U"])
        truth.append("U")
    same("".join(truth), target, "pre-registered truth")
    final = dict(jobs=[[k, *s] for k, s in jobs.items()], history=history,
                 effects=effects, inbox=inbox)
    same(row["log"], log, "barrier, decision, read count or reply")
    same(row["final"], final, "durable state")
    physical = len(row["final"]["inbox"]) if fault == "external" else sum(
        x[2] == "a" for x in row["final"]["effects"])
    tally["physical"] = physical
    tally["extra"] = max(0, physical - 1)
    tally["duplicate_runs"] = int(physical > 1)
    tally["clean_recovery"] = int(tally["lost"] and not any(
        tally[k] for k in ("pending", "extra", "unsafe_write", "false_stop")))
    tally["incorrect_runs"] = int(bool(tally["unsafe_write"] or tally["false_stop"]))
    return tally


def grade(group, rows):
    table = plan(group)
    remaining = {(s, k, m) for s in SEEDS[group] for k in table for m in METHODS}
    totals = {m: Counter() for m in METHODS}
    pairs = {}
    details = {}
    for row in rows:
        seed, case, method = row["seed"], row["case"], row["method"]
        key = seed, case, method
        require(key in remaining, "duplicate or unexpected run")
        remaining.remove(key)
        actions, truth = table[case]
        same(row["actions"], actions, "schedule")
        origin = [row["initial"], row["text"]]
        same(origin, pairs.setdefault((seed, case), origin), "unmatched inputs")
        try:
            counts = reconstruct(row, truth)
        except ValueError as exc:
            raise ValueError((key, str(exc))) from exc
        totals[method].update(counts)
        details[key] = counts
    require(not remaining, "missing run")
    return totals, details


def load(group):
    return [json.loads(line) for line in
            (HERE / (group + ".jsonl")).read_text(encoding="utf-8").splitlines()]


if __name__ == "__main__":
    import sys
    for g in sys.argv[1:]:
        print(g, json.dumps(grade(g, load(g))[0], sort_keys=True, indent=2))
