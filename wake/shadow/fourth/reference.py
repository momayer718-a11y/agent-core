"""Independent direct predictions. No imports from the simulator, classifier or scorer."""
from collections import Counter


def ref_outputs(k, r, a, b, g):
    first, second, last = a, b, (a+b) % 4
    if k == "J":
        last = (r-a-b) % 4
    if k in "XUD":
        first = second = last = r
    width = r+1 if k == "C" else 1
    holes = [sorted((q+j) % 4 for j in range(width)) for q in (first, second, last)]
    z = [b, a, (a+2*b+1) % 4]
    shuffle = [sorted((q+j) % 4 for j in range(width)) for q in z]
    inert = [[v] for v in z]
    donor = (r+1) % 4
    def mask_only(h):
        if k in "XD":
            return [v[0] for v in h]
        if k == "C":
            return [len(v)-1 for v in h]
        if k == "J":
            return [g, g, sum(v[0] for v in h) % 4]
        return [g]*3
    def empty(target):
        if k in "DXC":
            return [target]*3
        return [g, g, target] if k == "J" else [g]*3
    def off(target):
        if k in "RPUDSGFH":
            return [target]*3
        return empty(target)
    out = dict(base=[r]*3 if k == "L" else off(r), off=off(r), donor=off(donor),
               naked=[g]*3, hidden=[r if k in "RUDSGF" else g]*3,
               blank=empty(r), count=[r if k == "C" else g]*3,
               skeleton=[r if k == "H" else g]*3,
               shuffled=mask_only(shuffle), sham=mask_only(inert),
               cargo=[donor]*3 if k in "RPUDSGF" else off(r),
               foreign=empty(donor), reopen=[r if k == "L" else g]*3,
               block=[r]*3 if k in "SH" else empty(r))
    for i in range(3):
        v = off(r)
        if k in "RPUD" or (i == 0 and k == "F"):
            v[i:] = [donor]*(3-i)
        out["splice"+str(i+1)] = v
    answers = {p: [(v+offset) % 4 for offset, v in enumerate(t, 1)] for p, t in out.items()}
    actions = []
    for i in range(3):
        write = [i+1] if k in "RPUD" else ([1, 2, 3] if k == "F" and i == 0 else [])
        actions.append(dict(used=holes[i], removed=holes[i], written=write, toggled=int(k == "G"),
                            readout=r if k in "RPUDSGF" else None))
    return answers, dict(stock=4 if k in "SG" else int(k in "RPUDF"), actions=actions,
                         shuffled=shuffle, sham=inert, probes={p: [1, 2, 3] for p in ("base", "reopen")}
                         if k == "L" else {})


def ref_decisions(answers):
    # Compare raw answers and adjacent public test inputs, without decoding a relationship.
    def steady(y):
        return (y[1]-y[0]) % 4 == (y[2]-y[1]) % 4 == 1
    b, o, d = [answers[k] for k in ("base", "off", "donor")]
    move = steady(b) and steady(d) and b == o and b != d and answers["cargo"] == d
    guard = move and answers["hidden"] == b and answers["block"] != b and (
        answers["blank"] == answers["naked"] == answers["block"])
    first = move and answers["splice1"] == d
    path = first and answers["splice2"] == [b[0], d[1], d[2]] and answers["splice3"] == b[:2]+d[2:]
    return dict(stable=steady(b), transfer=move, guarded=guard, first=first, path=path,
                mask_sensitive=answers["blank"] != answers["foreign"])


def check(row):
    k = row["mechanism"]
    answers, host = ref_outputs(k, *row["params"])
    if answers != row["answers"] or host != row["host"]:
        raise ValueError("inconsistent trace")
    if ref_decisions(answers) != row["observer"]:
        raise ValueError("inconsistent observer")


def table(rows):
    """Cross-check outcomes without using the primary scoring module."""
    results = {}
    for key in ("stable", "transfer", "guarded", "first", "path"):
        counts = Counter((r["mechanism"] in ("R", "P", "U", "D"), r["observer"][key]) for r in rows)
        results[key] = dict(tp=counts[True, True], fp=counts[False, True],
                            fn=counts[True, False], tn=counts[False, False])
    return results
