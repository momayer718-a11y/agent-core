"""Expand an original trial. Run with: python3.14 -B inspect_case.py dev 22 shared one"""

import json
import sys

from habit import choose
import shadow
import world


def expand(stage, number, wire, method):
    if stage not in ("dev", "test") or wire not in ("shared", "split") or method not in world.ARMS:
        raise ValueError("expected a stage, case, shared or split, and a method")
    if number < 0:
        raise ValueError("negative index")
    item = list(world.inputs(stage))[number]
    other = "split" if wire == "shared" else "shared"
    row = shadow.load(stage+"_"+wire)[number]
    peer = shadow.load(stage+"_"+other)[number]
    pair = world.dates(item, plain=method == "plain")
    w = item.words()[0]
    edit = 5+w.index("1") if "1" in w else -1
    history = [[], []]
    expanded = []
    for i, ((a, b), (wait, dw, dp)) in enumerate(zip(pair, world.unpack(row[method]), strict=True)):
        records = {}
        for s, arrival in enumerate((a, b)):
            delay, span = (0, dp) if s == item.lead else (wait, dw)
            obs = [(at-arrival, t, d) for at, t, d in history[s]]
            mode = method.removeprefix("hide").removeprefix("swap")
            if method != "direct" and not (method == "drop" and i >= world.WARM):
                threshold = {"keep": None, "drop": None, "plain": None,
                             "2": 2, "two": 2}.get(mode, 1)
                assert delay == choose(obs, threshold, accept_normal=method == "loose")
            shown = span
            if s != item.lead and i == edit:
                if method.startswith("hide"):
                    shown = None
                if method.startswith("swap"):
                    shown = world.unpack(peer["keep"])[i][1]
            history[s].append((arrival, delay, shown))
            sent = arrival+delay
            records["AB"[s]] = dict(past=obs, arrive=arrival, wait=delay, send=sent,
                                     start=sent+span-1, done=sent+span, known=sent+span,
                                     shown=shown, total=delay+span, late=delay+span > 2)
        expanded.append(records)
    return {"case": item._asdict(), "wire": wire, "method": method, "rounds": expanded}


if __name__ == "__main__":
    stage, n, wire, method = sys.argv[1:]
    print(json.dumps(expand(stage, int(n), wire, method), indent=2))
