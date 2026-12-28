"""Two-stroke sample. Replaces sample.csv."""
import csv
from fractions import Fraction as Q
from motion import run
from gate import loads


def main():
    d = Q(64, 100)
    group = {}
    with open('sample.csv', 'w', newline='') as fp:
        out = csv.writer(fp, lineterminator='\n')
        out.writerow(['kind', 'a', 'b', 'peak', 'low', 'end1', 'end2', 'heat'])
        for k, orig in loads():
            nominal = {'S': Q(1, 5), 'F': Q(3, 5)}
            fs = tuple(2*f-nominal[label] for f, label in zip(orig, k))
            paths = run((d, -d), fs)
            top = max(p.high for p in paths)
            heat = sum(p.heat for p in paths)
            group.setdefault(k, []).append((top, heat, fs))
            assert all(p.end == 0 for p in paths)
            out.writerow([k, fs[0], fs[1] if len(fs)==2 else '', top, min(p.low for p in paths),
                          paths[0].end, paths[1].end if len(fs)==2 else '', heat])
    for k, data in group.items():
        print(k, len(data), 'peaks', *(float(m(data)[0]) for m in (min, max)),
              'heat', *(float(m(x[1] for x in data)) for m in (min, max)))


if __name__ == '__main__':
    main()
