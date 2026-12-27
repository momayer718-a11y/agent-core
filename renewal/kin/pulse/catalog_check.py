"""Cross-check with machine-to-port assignments, byte substitutions and independent action reads."""
from itertools import combinations,permutations,product
from collections import Counter
from functools import lru_cache
import json

from . import draw
from .surface import require


@lru_cache(1)
def permuted():
    people=[bytes(p) for p in permutations(range(8))]
    ix={p:j for j,p in enumerate(people)}
    swap={}
    for i,j in combinations(range(8),2):
        trans=bytes.maketrans(bytes([i,j]),bytes([j,i]))
        swap[str(i)+str(j)]=[ix[p.translate(trans)] for p in people]
    return people,swap


@lru_cache(5)
def edge_columns(code):
    p,_=permuted()
    adjacent=[set() for i in range(8)]
    for a,b in code.split('.'):
        adjacent[int(a)].add(int(b))
        adjacent[int(b)].add(int(a))
    value=[[2 if j in a else int(bool(a & b)) for j,b in enumerate(adjacent)]
           for a in adjacent]
    return {(u,v):bytes(value[q[u]][q[v]] for q in p)
            for u,v in combinations(range(8),2)}


def resolve(table):
    # Use the set of columns reached by each level of simultaneous maximum counts.
    n=len(table)
    options=[]
    for row in table:
        choices={j for j in range(n) if all(row[j]>=z for z in row)}
        options.append(choices)
    return {tuple(sorted((path.count(j) for j in range(n)),reverse=True))
            for path in product(*options)}


@lru_cache(100)
def calculate(code,jobs):
    columns=edge_columns(code)
    points=list(map(sum,zip(*(columns[edge] for edge in jobs),strict=True)))
    freq=Counter(points)
    classes={x:k for k,x in enumerate(sorted(freq))}
    n=len(classes)
    first=[classes[x] for x in points]
    offset=[n*i for i in first]
    data={}
    for label,permutation in permuted()[1].items():
        # Encode the observed cells and reconstruct the numeric grid from their frequencies.
        cells=Counter(u+first[v] for u,v in zip(offset,permutation,strict=True))
        matrix=[[cells[n*i+j] for j in range(n)] for i in range(n)]
        data[label]=resolve(matrix)
    return {str(k):v for k,v in freq.items()},data


def check_inputs(rows):
    candidates=sorted(((group['block'],u['i'],u['j'],u['code']),u)
                      for group in json.loads(draw.SOURCE.read_text()) for u in group['identical'])
    require(len(candidates)==len(rows)==50,'catalog length')
    for rec,(index,origin) in zip(rows,candidates,strict=True):
        require(tuple(rec['key'])==index,'misindexed')
        for side in ('left','right'):
            hist,answers=calculate(index[3],tuple(sorted(tuple(sorted(e)) for e in origin[side])))
            require(hist==origin['hist'] and len(answers)==len(rec['moves'])==28,'wrong catalogue')
            for move,solutions in answers.items():
                require(solutions==set(map(tuple,rec['moves'][move][side])),'bad solution')
        for entry in rec['moves'].values():
            pairs={tuple(sorted((i,j))) for i in map(tuple,entry['left'])
                   for j in map(tuple,entry['right'])}
            gaps={sum(abs(z-v) for z,v in zip(a,b,strict=True))//2 for a,b in pairs}
            require(sorted(pairs)==[tuple(map(tuple,s)) for s in entry['pairs']] and
                    sorted(gaps)==entry['distances'],'lost witness')


def read_pick(b,a):
    page=(draw.HERE/'live'/f'{b:02}-F{a}.md').read_text()
    commands=json.loads(page.split('```json\n')[1].split('\n```')[0])
    val=commands['end']
    rows=[row.split() for row in page.split('```text\n')[1].split('\n```')[0].splitlines()]
    ports=next(r[1:] for r in rows if r[0]=='行号')
    grid=[list(map(int,r[1:])) for r in rows if r[0].isnumeric()]
    require(len(ports)==len(grid)==len(val) and
            all(row[ports.index(v)]==max(row) for row,v in zip(grid,val,strict=True)),'real score')
    return sorted((val.count(c) for c in ports),reverse=True)


def check_results(directory,records):
    n=0
    for pair in ('AB','XY'):
        tests={}
        for b in range(1,11):
            tests[f'{b:02}']=[sorted(read_pick(b,a) for a in pair)]
        tests['joint']=[tests[f'{b:02}'][0] for b in range(1,6)]
        for tag,expected in tests.items():
            row=records[tag+'-'+pair]
            gaps=[sum(abs(x-y) for x,y in zip(a,b,strict=True))//2 for a,b in expected]
            require(row['pairs']==expected and row['distances']==gaps,'changed input')
            for check in ['gap_any','gap_fixed','shapes_any','shapes_fixed']:
                witness={}
                graph_keys=set()
                for number,rec in enumerate(directory,1):
                    moves=set(rec['moves'])
                    if check.endswith('fixed'):
                        moves&={'25'}
                    for k,dist in zip(expected,gaps,strict=True):
                        if check.startswith('gap'):
                            moves&={m for m,z in rec['moves'].items() if dist in z['distances']}
                        else:
                            moves&={m for m,z in rec['moves'].items() if k in z['pairs']}
                    if moves:
                        witness[str(number)]=sorted(moves)
                        graph_keys.add(tuple(rec['key'][:3]))
                ref=row['hits'][check]
                require((ref['n'],ref['g'])==(len(witness),len(graph_keys)) and
                        ref['witness']==witness and list(map(tuple,ref['graphs']))==sorted(graph_keys),
                        'wrong intersection')
                n+=1
    require(n==88 and len(records)==22,'coverage')
    return n


if __name__=='__main__':
    data=json.loads((draw.HERE/'catalog.json').read_text())
    n=check_results(data['directory'],data['records'])
    check_inputs(data['directory'])
    print('verified 2800 tables and',n,'inverse lookups')
