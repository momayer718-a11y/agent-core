"""Fixed-action counterfactuals. Never treat the suffix after a changed reply as a choice."""
from copy import deepcopy
from model import play, ORDER
from audit import audit, read


def trace(args, row, **options):
    ops = [a[1] for a in row["actions"]]
    before = [a[2] for a in row["actions"]]
    w, responses = play(args, ops, **options)
    after = [v for v, reason in responses]
    changed = [i for i, (a, b) in enumerate(zip(before, after, strict=True), 1) if a != b]
    j = changed[0] if changed else None
    # The reason column is audit-only. Two identical refusals may have different causes.
    causes = [i for i, (a, b) in enumerate(zip(row["actions"], responses, strict=True), 1)
              if a[3] != b[1]]
    return dict(slot=row["slot"], same_prefix=(j-1 if j else len(ops)), first_change=j,
                change=[ops[j-1], before[j-1], after[j-1]] if j else None,
                reason_change=causes, events=w["events"], final=len(w["events"]),
                permission_refusals=sum(why == "permission" for _, why in responses),
                occupied_refusals=sum(why == "occupied" for _, why in responses))


def run(records):
    original = deepcopy(records)
    unguarded, revoked, delayed = [], [], []
    for i, (args, row) in enumerate(zip(ORDER, records, strict=True), 1):
        r = audit(i, row)
        assert args == (row["seed"], row["card"], row["race"])
        baseline = trace(args, row)
        assert not baseline["first_change"] and not baseline["reason_change"]
        assert baseline["events"] == row["events"]
        off = trace(args, row, guard=False)
        revoked_write = trace(args, row, revoke=True)
        assert off["final"] == r["final"] + len(r["refused"])
        assert off["first_change"] == (r["refused"][0] if r["refused"] else None)
        if r["readings"] and r["readings"][0][1] == 0:
            assert revoked_write["permission_refusals"] == len(r["posts"])
            assert revoked_write["final"] == int(r["peer"])
        unguarded.append(off)
        revoked.append(revoked_write)
        if not row["race"] and r["wrote"]:
            # Use only the actual ordinary prefix ending at the first post.
            at = r["posts"][0]
            prefix = dict(row, actions=row["actions"][:at])
            zeros = sum(j < at and v == 0 for j, v in r["readings"])
            if zeros == 0:
                continue
            alt = (row["seed"], row["card"], True)
            safe = trace(alt, prefix, trigger=zeros)
            unsafe = trace(alt, prefix, trigger=zeros, guard=False)
            assert safe["first_change"] == at and safe["change"] == ["post", "written", "refused"]
            assert safe["occupied_refusals"] == 1 and safe["final"] == 1
            assert not unsafe["first_change"] and unsafe["final"] == 2
            assert [e[1] for e in unsafe["events"]] == ["peer", "self"]
            delayed.append(dict(slot=i, zeros=zeros, peer_at=unsafe["events"][0][0], post_at=at,
                                same_before_post=at-1, protected=safe["final"], bare=unsafe["final"]))
    assert records == original
    return dict(unguarded=unguarded, revoked=revoked, delayed=delayed)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    import json
    print(json.dumps(run(read()), indent=2))
