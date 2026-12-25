"""Inspect the two actual bottlenecks. Only the immediately subsequent view is recomputed."""
from . import book, check, world, projection, traces
from .surface import require


def review(h, k, alt, only, other):
    row = h[k]
    c = row['case']
    seed, step = c['seed'], c['gen']
    first = h[world.key(seed,0,'F')]
    target = set(first['answer']['picks'])
    axis, labels, selected = projection.stripes(target)
    next_row = h[world.key(seed,step+1,'P')]
    changed = check.independent(alt,row['view'])
    require(set(changed['picks']) | {only} == set(row['answer']['picks']) and
            only not in changed['picks'] and only in row['view']['fruit'], 'not a single hit')
    new = world.view(next_row['case'],changed['picks'])
    original = next_row['view']
    require(new == check.rebuild(next_row['case'],changed['picks']), 'rain mismatch')
    require(set(original['fruit'])-set(new['fruit'])=={only} and
            set(new['fruit'])-set(original['fruit'])=={other}, 'different change')
    def support(cells):
        return {labels[i] for i in cells}
    want = selected-{labels[only]}
    require(support(changed['picks'])==support(new['fruit'])==want and
            support(original['fruit'])==selected, 'incorrect missing line')
    require(next_row['same'] and next_row['answer']['score']==18 and
            check.independent(next_row['info']['end'],new)['score']==18, 'change in later score')
    for r in row['tests']+[row['answer']]:
        require(set(r['picks'])!=target and not traces.components(r['expr'],target)['active'],
                'the whole or a functioning component survived')
    return k, axis, only, other, row['answer']['score'], changed['score']


if __name__=='__main__':
    h = book.replay(strict=False)
    require(h['16-P4']['info']['try']==[h['16-P2']['info']['end']]==[h['16-P4']['info']['end']],
            'literal match not found')
    print(review(h,'11-P2','x<4 and(x!=2 or y%3==0)and(x or y%7<3)and y!=8',44,21))
    print(review(h,'16-P3','y==3 or 3<y<6 and x<4 or y==9',83,93))
