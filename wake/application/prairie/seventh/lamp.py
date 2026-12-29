"""Compare ready-lamp policies with separate plans for known totals."""
import json
from pathlib import Path
from machine import compile_table, replay
from matched import limits, longest, truncate, label_ranges


def bounds(words, merge):
    """Return maximum endpoints admitting separate or directly merged words."""
    right = []
    for left, w in enumerate(words):
        if w is None:
            right.append(None)
            continue
        end = left
        table = {}
        for t in range(left, len(words)):
            if words[t] is None:
                break
            if merge:
                single = compile_table(merge, merge, {t:words[t]})
                if any(k in table and table[k] != v for k, v in single.items()):
                    break
                table.update(single)
            end = t
        right.append(end)
    return right


def run():
    half = 0
    for name in ('known', 'stress'):
        path = Path(__file__).with_name(name + '.jsonl')
        with path.open(encoding='utf-8') as source:
            for line in source:
                case = json.loads(line)
                if name == 'stress':
                    half += case['half']
                g, words = case['groups'], case['words']
                low, m, width = limits(g)
                row = dict(groups=g, separate=bounds(words, None), merge=bounds(words, g),
                           labels=label_ranges(g), right=[], word=[], half=0)
                for left in range(m+2):
                    if not low <= left <= m:
                        row['right'].append(None)
                        row['word'].append(None)
                        continue
                    right = min(m, left+width-1)
                    w = longest(g, left, right)
                    plans = {p:truncate(w, p) for p in range(left, right+1)}
                    table = compile_table(g, g, plans)
                    for p, expected in plans.items():
                        assert replay(g, g, m+1, p, table) == expected
                        row['half'] += 2*len(expected)
                    row['right'].append(right)
                    row['word'].append(w)
                half += row['half']
                assert half <= 20_000_000
                print(json.dumps(row, separators=(',', ':')), flush=True)


if __name__ == '__main__':
    run()
