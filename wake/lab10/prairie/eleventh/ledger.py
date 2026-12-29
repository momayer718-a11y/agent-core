"""Small ASCII tables for deterministic runs. No dependencies beyond Python."""
from pathlib import Path


def require(test, context):
    if not test:
        raise AssertionError(context)


def words(n):
    for i in range(1 << n):
        yield format(i, f'0{n}b')


def period(w):
    return (w+w).find(w, 1)


def primitive(n):
    return (w for w in words(n) if period(w) == n)


def rotate(w, k):
    k %= len(w)
    return w[k:]+w[:k]


def render(header, rows):
    lines = [header]
    width = len(header.split(','))
    for row in rows:
        cells = list(map(str, row))
        require(len(cells) == width, row)
        line = ','.join(cells)
        require(line.count(',') == width-1 and '\n' not in line, line)
        lines.append(line)
    return ('\n'.join(lines)+'\n').encode('ascii')


def save(tables):
    for name, header, rows in tables:
        raw = render(header, rows)
        require(len(raw) < 4000000, (name, len(raw)))
        print(name, len(rows), len(raw))
        Path(name+'.csv').write_bytes(raw)
