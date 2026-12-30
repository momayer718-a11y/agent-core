"""Paired checks implied by the existing design. No new schedules or actions."""

from collections import Counter, defaultdict
from pathlib import Path

from audit_motion import eq, rows


def pair_table(stage, kind):
    cases = list(rows(stage + "_work"))
    registry = {}
    tag = stage + "_" + kind + "_"
    reads = [rows(tag + s) for s in ("wire", "pre", "timing")]
    for r, decisions, timing in zip(*reads, strict=True):
        case = cases[int(r["case"])]
        if case["gate"] not in ("X", "Y", "twin") or r["mode"] == "e":
            continue
        key = case["word"], case["gate"], r["names"], r["mode"]
        if key in registry:
            raise ValueError("repeated case")
        run = decisions.pop("run")
        eq(run, r["run"], "decision record")
        registry[key] = (r["wire"], decisions, timing["T"], timing["cause"])
    totals = defaultdict(Counter)
    for (w, gate, names, mode), (wire, actions, t, effect) in registry.items():
        if gate == "twin":
            continue
        c = totals[mode]
        if mode == "n" and gate == "X":
            other = registry[w, "twin", names, mode]
            eq((wire, actions, t), other[:3], "same record from an independent copy")
            c["twins"] += 1
            if t != "-":
                eq(other[3], "0", "no intervention effect")
                c["twin_firsts"] += 1
                c["twin_false"] += int(actions["match"][int(t)].isalpha())
        c["runs"] += 1
        mirrored = w.translate(str.maketrans("uv", "vu"))
        twin, answer, u, other_effect = registry[mirrored, "Y" if gate == "X" else "X", names, mode]
        eq(t, u, "same first loss")
        if t == "-":
            c["clean"] += 1
            continue
        c["firsts"] += 1
        eq({effect, other_effect}, {"1", "2"}, "opposite causal source")
        i = int(t)
        indistinct = wire[:5*i] == twin[:5*i]
        eq(wire[5*i], twin[5*i], "same next job")
        eq(indistinct, actions["match"][i] == ".", "exact identification boundary")
        if indistinct:
            c["same_past"] += 1
            for rule in actions:
                eq(actions[rule][:i+1], answer[rule][:i+1], "same judgments")
        else:
            c["different"] += 1
            eq(actions["match"][i].lower(), "ab"[int(effect)-1], "choice")
    for mode, c in sorted(totals.items()):
        yield dict(stage=stage, kind=kind, mode=mode,
                   **{k: c[k] for k in ("runs", "clean", "firsts", "same_past", "different",
                                         "twins", "twin_firsts", "twin_false")})


def pair_results():
    from records import table

    return {"pairs.csv": table(r for stage in ("dev", "hold") for kind in ("slide", "cart")
                               for r in pair_table(stage, kind))}


def check_markers():
    trials = {r["word"]: r for r in rows("marker_work")}
    eq(len(trials), 45056, "word set")
    for w, trial in trials.items():
        mirrored = trials[w.translate(str.maketrans("uv", "vu"))]
        eq((trial["x"], trial["y"]), (mirrored["y"], mirrored["x"]), "all mirror dates")
        for q, other in zip("xy", "yx"):
            mask = trial["effect_" + q]
            eq(mask.translate(str.maketrans("12", "21")), mirrored["effect_" + other],
               "opposite physical interventions")
    print("verified all fixed-source mirror histories and common-cause pairs", flush=True)


if __name__ == "__main__":
    eq(pair_results()["pairs.csv"], Path("pairs.csv").read_bytes(), "paired counts")
    check_markers()
