"""Synthetic two-rail fixture. One character per signal, '-' for absent."""
from random import Random
from pathlib import Path
import json
import sys

ROOT = Path(__file__).parent
MODES = ('base', 'noT', 'noD', 'noS', 'noL', 'neither', 'unplug',
         'zero', 'invert', 'noCPU')
GROUPS = dict(discovery=7310, holdout=8310)


def tick(kind, mode, a, b, x, y, lamp):
    local = int(kind != 'T' and mode not in ('noL', 'neither') and a and b)
    central = int(kind in 'TR' and mode not in ('noT', 'neither') and a+b == 2)
    request = local | central
    link = int(mode != 'unplug')
    p = q = raw = wire = out = '-'
    if request:
        if link:
            if kind != 'D':
                p, q = x, y
            elif mode != 'noD':
                p, q = x ^ y, 0
            if p != '-' and mode != 'noCPU':
                raw = 0 if mode == 'zero' else p ^ q
                wire = raw ^ int(mode == 'invert')
        if kind == 'S':
            if mode != 'noS':
                out = x ^ y
        else:
            out = wire
    return ''.join(map(str, (a, b, x, y, local, central, request, link,
                            p, q, raw, wire, out, lamp))), out


def generate(start):
    for seed in range(start, start+16):
        rng = Random(seed)
        tape = [[rng.randrange(2) for _ in range(4)] for _ in range(64)]
        for kind in 'LTDSR':
            for mode in MODES:
                lamp = '-'
                rows = []
                for bits in tape:
                    row, lamp = tick(kind, mode, *bits, lamp)
                    rows.append(row)
                yield [seed, kind, mode, rows, lamp]


def render(group):
    return ''.join(json.dumps(row, separators=(',', ':'))+'\n'
                   for row in generate(GROUPS[group]))


if __name__ == '__main__':
    group = sys.argv[1]
    with (ROOT / (group+'.jsonl')).open('x') as stream:
        stream.write(render(group))
