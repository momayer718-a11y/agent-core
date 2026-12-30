"""Descriptive provenance check on the frozen prefix edits. No new rollouts."""

from collections import Counter, defaultdict

from calendar_check import decode, emit, moves, require, rows, starts


def origins(evidence):
    ledger, totals = [], defaultdict(Counter)
    for batch in ("dev", "hold"):
        boards = {r["case"]: r for r in rows(evidence, batch + "_cases")}
        plain = {r["case"]: r for r in rows(evidence, batch + "_learn")}
        exact = defaultdict(set)
        tapes = defaultdict(list)
        for k, meta in boards.items():
            world = plain[k]
            first = int(world["first"]) if world["first"] else None
            gate = meta["gate"]
            for p, name in enumerate("ab"):
                dates = decode(meta[name])
                fixed = (gate, meta["phase"], p, dates)
                tapes[fixed].append(k)
                clock = starts(world)[p]
                for j, t in enumerate(dates):
                    if first is not None and t > first:
                        break
                    if world["wait_" + name][j+1] == "0":
                        key = gate, dates[:j+1], tuple(s+1 for s in clock if s < t)
                        exact[key].add((k, p))
        for row in rows(evidence, batch + "_edit"):
            k = row["case"]
            meta, original = boards[k], plain[k]
            p, j, t, lo, hi = (int(row[x]) for x in ("who", "idx", "at", "lo", "hi"))
            gate, dates = meta["gate"], decode(meta["ab"[p]])
            shown = [s+1 for s in starts(original)[p] if s < t]
            shown[lo:hi] = [a+1 for a in dates[lo:hi]]
            group = exact[gate, dates[:j+1], tuple(shown)]
            same = sorted(case for case, q in group
                          if p == q and boards[case]["phase"] == meta["phase"]
                          and boards[case]["ab"[p]] == meta["ab"[p]])
            direct = []
            for case in tapes[gate, meta["phase"], p, dates]:
                acts = moves(plain[case])
                if acts[p][j]:
                    continue
                eligible = all(not act or a >= t for s in (0, 1)
                               for a, act in zip(decode(boards[case]["ab"[s]]), acts[s]))
                if eligible and [s+1 for s in starts(plain[case])[p] if s < t] == shown:
                    direct.append(case)
            require(sorted(direct) == same and (k, p) not in group, "bad prefix match")
            ordered = int(row["ordered"])
            require(ordered or not group, "out-of-order natural history")
            ledger.append(dict(case=k, who=p, idx=j, ordered=ordered, local_matches=len(group),
                               strict_matches=len(same), witness=same[0] if same else ""))
            for name, flag in (("all", True), ("ordered", ordered),
                               ("local", group), ("strict", same)):
                acc = totals[batch, gate, name]
                acc["edits"] += int(bool(flag))
                acc["joint"] += int(bool(flag)) * int(row["versus_joint"])
                acc["hurt"] += int(bool(flag)) * int(row["versus_hurt"])
                acc["unchanged"] += int(bool(flag) and starts(row) == starts(original))
    summary = [dict(batch=b, gate=g, subset=s, **c) for (b, g, s), c in totals.items()]
    return {"prior_matches.csv": emit(ledger), "origins.csv": emit(summary)}
