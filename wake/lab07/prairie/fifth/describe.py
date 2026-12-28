import json
from collections import Counter

def sign(k):
    return (k > 0)-(k < 0)

def describe(name, n=12, m=9):
    rows = [json.loads(row) for row in open(name)]
    print(name, len(rows), [(sum(r[i] for r in rows), sum(bool(r[i]) for r in rows)) for i in (1,2)])
    all_e = [(seed, *event) for seed, _, _, events in rows for event in events]
    print(len(all_e), len(set(e[0] for e in all_e)))
    for strong in (True, False):
        data = [e for e in all_e if bool(e[4]) != strong]
        print('strong', strong, len(data), len(set(e[0] for e in data)), Counter((e[3]-e[2])%n for e in data))
        for i in (5,6,7):
            print(i, 'signs', Counter(sign(e[i][1]) for e in data),
                  'rings', {s:len(set(e[0] for e in data if sign(e[i][1])==s)) for s in (-1,0,1)},
                  'immediate', Counter(sign(e[i][1]) for e in data if 0 < abs(e[i][1]) <= m),
                  'first', min((abs(e[i][1]), e[:4]) for e in data if e[i][1]) if any(e[i][1] for e in data) else None,
                  'terminal c', Counter(sign(e[i][2]) for e in data),
                  'mass',Counter(sign(e[i][3]) for e in data))
        print('joint',Counter((sign(e[5][1]),sign(e[6][1])) for e in data))
    return all_e

if __name__ == '__main__':
    describe('first.jsonl')
