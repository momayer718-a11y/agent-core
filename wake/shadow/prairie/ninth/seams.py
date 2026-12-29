"""Fair schedules with two frozen endpoints and a repeatable extension."""
from schedules import Board, paired, components, cycle, digits, word
from rings import contexts


def period(rule, edge):
    # Neighbors held at -edge and edge. The middle site starts at zero.
    index = contexts(4)
    x = 0
    for t in range(1, 5):
        pair = tuple(sorted(((-edge-x) % 4, (edge-x) % 4)))
        x = (x + rule[index[pair]]) % 4
        if not x:
            return t
    return 0


def find(graph, n):
    back = [[] for _ in graph]
    live = set(range(len(graph)))
    for i, row in enumerate(graph):
        for j in row:
            if j in live:
                back[j].append(i)
    for block in components(graph, back, live):
        if all(any(graph[i][j] in block for i in block) for j in range(n)):
            return min(block), cycle(graph, block, n)
    return None, ''


def experiment(lines):
    rows = ['n,rule,edge,single_return,fair_loop,start,schedule']
    for n in (5, 7):
        b = Board(n)
        size = 4**(n-2)
        for rule in paired(lines):
            for e in range(4):
                # Station 0 has color 0, station 1 has color e.
                # Selecting either endpoint is legal only at a hold.
                offset = e*size
                graph = [tuple(-1 if j < 2 and rule[t] else dest[rule[t]]-offset
                               for j, (t, dest) in enumerate(row))
                         for row in b.named[offset:offset+size]]
                start, trace = find(graph, n)
                example = digits(word(start+offset, n)) if start is not None else ''
                rows.append(','.join(map(str, (n, digits(rule), e, period(rule, e),
                                               int(start is not None), example, trace))))
    return rows


if __name__ == '__main__':
    from pathlib import Path
    lines = Path('passed.csv').read_text().splitlines()
    Path('seams.csv').write_text('\n'.join(experiment(lines))+'\n')
