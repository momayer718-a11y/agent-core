"""Inspect one previously recorded eight-job example, without running a device."""

import argparse
import csv
from pathlib import Path


HERE = Path(__file__).resolve().parent


def case(world, order, site, direction):
    if world not in ("pan", "wheel") or site not in ("a", "b", "c") or direction not in (-1, 1):
        raise ValueError("unknown case")
    with (HERE / f"eight_{world}.csv").open(encoding="utf-8") as source:
        row = next((r for r in csv.DictReader(source)
                    if r["order"] == order and r["site"] == site
                    and int(r["direction"]) == direction), None)
    if row is None:
        raise ValueError("order must be ca followed by six letters from abc")
    with (HERE / "variety_patterns.csv").open(encoding="utf-8") as source:
        patterns = {r["number"]: r for r in csv.DictReader(source)}

    normal, shifted = row["normal"].split("/"), row["shifted"].split("/")
    linked = "abc"[("abc".index(site) + direction) % 3]
    found = order.find(linked, 2)
    reset = found + 1 if found >= 0 else len(normal)
    tapes = {"quiet": normal, "physical": shifted,
             "meter": shifted[:reset] + normal[reset:], "stuck": shifted}
    known = "next" if direction == 1 else "previous"
    for mode, views in tapes.items():
        series = patterns[row[mode]]
        returned = row["faulty"] if mode == "physical" else row["old"]
        for i, query in enumerate(order):
            # Read only the mask already recorded at the preceding close.
            masks = [series[key][2 * i] for key in ("instant", "twice", "diverse", known)]
            yield mode, i + 1, views[i], masks, query, row["old"][i], returned[i]


def names(mask):
    return "".join(q for i, q in enumerate("abc") if int(mask) & (1 << i)) or "-"


def show(world, order, site, direction):
    modes = dict(quiet="平静", physical="实变", meter="表偏", stuck="卡住")
    print("下列范围在请求到达前已登记。短横为未暂缓，星号为旧答有误。")
    print("拍   ABGHMST   立即  两次  两种  知线   请求  旧答  实收")
    for mode, t, view, masks, query, old, product in case(world, order, site, direction):
        if t == 1:
            print(modes[mode])
        holds = "     ".join(map(names, masks))
        suffix = " *" if old != product else ""
        print(f"{t:2}   {view}    {holds}      {query}     {old}     {product}{suffix}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", choices=["wheel", "pan"])
    parser.add_argument("order")
    parser.add_argument("site", choices=list("abc"))
    parser.add_argument("direction", type=int, choices=[-1, 1])
    options = parser.parse_args()
    try:
        show(**vars(options))
    except ValueError as error:
        parser.error(str(error))
