"""Negative controls on in-memory copies; no new experimental samples."""
from copy import deepcopy
from audit import observed
from check import verify
from oracle import load, same


def must_reject(label, fn, reason):
    try:
        fn()
    except ValueError as exc:
        if reason not in str(exc):
            raise
        return label
    raise RuntimeError("accepted " + label)


def challenge(groups):
    rejected = []
    dev = groups["dev"]
    rejected.append(must_reject("missing", lambda: verify("dev", dev[:-1]), "missing run"))
    rejected.append(must_reject("duplicate", lambda: verify("dev", dev[:-1] + dev[:1]),
                                "duplicate or unexpected run"))

    def mutate(group, case, method, label, edit, reason):
        edited = deepcopy(groups[group])
        row = next(r for r in edited if r["case"] == case and r["method"] == method)
        edit(row)
        rejected.append(must_reject(label, lambda: verify(group, edited), reason))

    def reverse(row):
        row["log"][1], row["log"][3] = row["log"][3], row["log"][1]

    def hide(row):
        row["final"]["inbox"].pop()
        row["log"] = [e for e in row["log"] if not (e[0] == "receive" and e[-1] == 2)]

    def restore_reply(row):
        event = next(e for e in row["log"] if e[0] == "result")
        event[2] = "W"

    def change_outcome(row):
        event = next(e for e in row["log"] if e[0] == "result")
        event[1:3] = ["D", "D"]

    mutate("dev", "after_peer", "split", "reordered_barriers", reverse, "barrier")
    mutate("dev", "confirm", "tx", "invented_ack", restore_reply, "reply")
    mutate("hold", "across", "tx", "wrong_reason", change_outcome, "decision")
    mutate("hold", "twice", "old", "contradictory_state",
           lambda r: r["final"]["jobs"][0].__setitem__(4, 1), "durable state")
    mutate("edge", "detached", "tx", "hidden_duplicate", hide, "barrier")
    row = next(r for r in dev if r["case"] == "before_edit" and r["method"] == "split")
    counts = observed(row)
    partial = dict(counts)
    del partial["self_deliveries"]
    rejected.append(must_reject("missing_zero", lambda: same(counts, partial, "fields"), "fields"))
    return rejected


if __name__ == "__main__":
    groups = {g: load(g) for g in ("dev", "hold", "edge")}
    for k, rows in groups.items():
        verify(k, rows)
    print("rejected", challenge(groups))
