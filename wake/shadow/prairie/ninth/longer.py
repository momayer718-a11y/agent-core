"""Post-selection check. Extend only the missing residue class via nine sites."""
from csv import DictReader
from rings import contexts, digits
from schedules import word, adjacent
from seams import period, find


def experiment(seams):
    lost = {}
    for row in DictReader(seams):
        if row['n'] == '5':
            lost.setdefault(row['rule'], True)
            if int(row['single_return']) and int(row['fair_loop']):
                lost[row['rule']] = False
    missing = sorted(r for r in lost if lost[r])
    if len(missing) != 16:
        raise ValueError('unexpected count')
    answer = [seams[0]]
    n = 9
    size = 4**(n-2)
    idx = contexts(4)
    for e in range(4):
        offset = e*size
        arcs = [list(adjacent(word(i+offset, n), idx)) for i in range(size)]
        for name in missing:
            rule = tuple(map(int, name))
            graph = [tuple(-1 if j < 2 and rule[t] else dest[rule[t]]-offset
                           for j, (t, dest) in enumerate(row)) for row in arcs]
            start, trace = find(graph, n)
            example = digits(word(start+offset, n)) if start is not None else ''
            answer.append(','.join(map(str, (n, name, e, period(rule, e),
                                              int(start is not None), example, trace))))
    return answer


if __name__ == '__main__':
    from pathlib import Path
    lines = Path('seams.csv').read_text().splitlines()
    Path('longer.csv').write_text('\n'.join(experiment(lines))+'\n')
