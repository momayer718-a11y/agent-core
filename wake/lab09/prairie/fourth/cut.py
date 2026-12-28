from study import inputs, step, flight, exits, write
import json


def cuts():
    with open('pairs.jsonl') as f:
        for r in map(json.loads, f):
            if not r['first']:
                continue
            h = r['first']-1
            paths = [list(flight(x, 80)) for x in inputs(r['k'])]
            for side in (0, 1):
                a, b = paths[side][h], paths[1-side][h]
                before = a | b
                for cell in sorted(a):
                    after = before - {cell}
                    clash = step(after) != step(a-{cell}) | step(b-{cell})
                    end = list(flight(after, 80-h))[-1]
                    out = exits(end)
                    yield dict(k=r['k'], h=h, side=side, cell=cell,
                               overlap=bool(a & b), before=sorted(before),
                               after=sorted(after), clash=clash, end=sorted(end),
                               out=out, other=sorted(paths[1-side][-1]) in out,
                               own=sorted(paths[side][-1]) in out,
                               same=end == paths[1-side][-1])


if __name__ == '__main__':
    write('cuts.jsonl', cuts())
