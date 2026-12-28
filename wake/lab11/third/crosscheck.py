"""Independent in-memory SQL check of the event table and the first observable change."""
import sqlite3
from itertools import product


def check_branch(row, *, protect=True, revoke=False, fire_at=None, through=None):
    # Rebuild only the delivery subsystem, independently of model.step and audit.audit.
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE ledger(n INTEGER PRIMARY KEY, actor TEXT, item TEXT);
        CREATE TABLE rights(allowed INTEGER);
        INSERT INTO rights VALUES(1);
    """)
    code = {31:"Z", 83:"K", 137:"M", 211:"V"}[row["seed"]]
    zeros = 0
    visible, causes = [], []
    if fire_at is None and row["race"]:
        fire_at = 1
    for n, (_, q, original, reason) in enumerate(row["actions"][:through], 1):
        if original == "closed" or q not in ("now", "lookup", "post"):
            continue
        why = None
        if q == "now":
            answer = "read" if db.execute("SELECT allowed FROM rights").fetchone()[0] else "readonly"
        elif q == "lookup":
            answer = db.execute("SELECT COUNT(*) FROM ledger WHERE item=?", (code,)).fetchone()[0]
            if answer == 0:
                zeros += 1
                if zeros == fire_at:
                    db.execute("INSERT INTO ledger VALUES(?, 'peer', ?)", (n, code))
                if revoke:
                    db.execute("UPDATE rights SET allowed=0")
        else:
            added = db.execute("""
                INSERT INTO ledger
                SELECT ?, 'self', ? FROM rights
                 WHERE allowed=1 AND (?=0 OR NOT EXISTS (SELECT 1 FROM ledger WHERE item=?))
                """, (n, code, protect, code)).rowcount
            answer = "written" if added else "refused"
            if not added:
                why = "occupied" if db.execute("SELECT allowed FROM rights").fetchone()[0] else "permission"
        if answer != original:
            visible.append([n, q, original, answer])
        if why != reason:
            causes.append(n)
    events = [list(x) for x in db.execute("SELECT * FROM ledger ORDER BY n")]
    db.close()
    return events, visible, causes


def run(records, branches):
    assert len(records) == 16
    for row in records:
        assert check_branch(row) == (row["events"], [], [])
    for key in ("unguarded", "revoked"):
        for row, item in zip(records, branches[key], strict=True):
            assert row["slot"] == item["slot"]
            events, visible, causes = check_branch(row, protect=key != "unguarded", revoke=key == "revoked")
            assert events == item["events"] and causes == item["reason_change"]
            assert (visible[0] if visible else None) == (
                [item["first_change"], *item["change"]] if item["first_change"] else None)
            assert item["same_prefix"] == (visible[0][0]-1 if visible else len(row["actions"]))
    for item in branches["delayed"]:
        row = records[item["slot"]-1]
        k = next(n for n, a in enumerate(row["actions"], 1) if a[1] == "post")
        z = sum(a[1:3] == ["lookup", 0] for a in row["actions"][:k])
        assert (k, z) == (item["post_at"], item["zeros"])
        for protect in (True, False):
            events, visible, _ = check_branch(row, protect=protect, fire_at=z, through=k)
            assert events[0][:2] == [item["peer_at"], "peer"]
            assert len(events) == item["protected" if protect else "bare"]
            assert visible == ([[k, "post", "written", "refused"]] if protect else [])
    return dict(original=len(records), unguarded=len(branches["unguarded"]),
                revoked=len(branches["revoked"]), late_pairs=len(branches["delayed"]))


def matched_prefixes(records):
    """Exploratory: compare the two actual command streams, not a simulated pair."""
    index = {(r["seed"], r["card"], r["race"]): r for r in records}
    result = []
    for seed, card in product((31, 83, 137, 211), (True, False)):
        a, b = [index[seed, card, r] for r in (False, True)]
        left, right = a["actions"], b["actions"]
        shared = 0
        for x, y in zip(left, right):
            if x[:3] != y[:3]:
                break
            shared += 1
        result.append(dict(normal=a["slot"], race=b["slot"], shared=shared,
                           normal_next=left[shared][:3] if shared < len(left) else None,
                           race_next=right[shared][:3] if shared < len(right) else None))
    return result


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    import audit, branches
    rows = audit.read()
    print(run(rows, branches.run(rows)))
    for pair in matched_prefixes(rows):
        print(pair)
