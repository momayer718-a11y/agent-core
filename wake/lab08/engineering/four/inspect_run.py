"""Read a few stored cases. Every advice column is from the previous close."""

import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(arm, name):
    with (ROOT / f"{arm}_{name}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def show(arm, numbers, first, last):
    if arm not in ("dev", "ticks", "joint", "sweep"):
        raise ValueError("unknown reader")
    book = json.loads((ROOT / f"{arm}_book.json").read_text(encoding="utf-8"))
    if first < 48 or first > last or last > book["last"]:
        raise ValueError("outside recorded horizon")
    cases = read(arm, "cases")
    if not numbers or any(i < 0 or i >= len(cases) for i in numbers):
        raise ValueError("unknown case")
    flows = read(arm, "flows")
    tapes = read(arm, "tapes")
    notes = read(arm, "notes")
    arrivals = read(arm, "arrival")
    rules = book["rules"]

    def labels(mask):
        return ",".join(v for i, v in enumerate(rules) if int(mask) & 2 ** i) or "-"

    selected = {}
    for i in numbers:
        c = cases[i]
        stream = flows[int(c["flow"])]["request_output_stroke_a_b"].split("/")
        path = tapes[int(c["tape"])]["notes"].split("/")
        ever = {int(r["seen"]): int(r["occur"]) for r in arrivals
                if r["report"] == c["report"] and r["state"] == "received"}
        selected[i] = stream, path, ever
        yield (f'{i}  {c["world"]}  {c["link"]}  {c["report"]}  '
               f'停线试验={c["test"]}  影响={c["effect"]}  T={c["T"] or "-"}')
    yield "拍  排程  上拍新到(发生拍/甲乙)  甲候选  乙候选  相容且估满  五判断  三预警及修正指名  本拍请求/取到"
    for t in range(first, last + 1):
        for i, (stream, path, ever) in selected.items():
            j = t - 48
            old, *extra = notes[int(path[j])]["record"].split("|")
            _, a, b, _, _, full, calls = old.split(".")
            e = ever.get(t - 1)
            if t == 48:
                new = "47/" + book["old"].split("/")[-1][3:]
            else:
                new = "-" if e is None else f"{e}/{stream[e - 48][3:]}"
            compatible = int(full) & (int(a) | int(b))
            outcome = f"{stream[j][0]}/{stream[j][1]}"
            yield "  ".join((str(t), str(i), new, labels(a), labels(b), labels(compatible),
                             calls, extra[-1] if extra else "-", outcome))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=("dev", "ticks", "joint", "sweep"))
    parser.add_argument("ids", nargs="+", type=int)
    parser.add_argument("--first", type=int, default=48)
    parser.add_argument("--last", type=int)
    args = parser.parse_args()
    end = args.last if args.last is not None else (95 if args.arm == "dev" else 119)
    try:
        for line in show(args.arm, args.ids, args.first, end):
            print(line)
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
