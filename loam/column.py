"""Local counterfactuals for the unfruitful column. No model is called."""
from . import book, check, world
from .surface import require


def compare(h, g, alternative):
    here, nxt = (h['01-P'+str(i)] for i in (g, g+1))
    trial = check.independent(alternative, here['view'])
    require(len(trial['picks']) <= 50, 'counterfactual exceeds capacity')
    other = world.view(nxt['case'], trial['picks'])
    require(other == check.rebuild(nxt['case'], trial['picks']), 'rain differs')
    real, imagined = (set(v['fruit']) for v in (nxt['view'], other))
    return dict(area=len(trial['picks']), hits=trial['n'], score=trial['score'],
                removed=sorted(real-imagined), added=sorted(imagined-real),
                later_score=check.independent(nxt['info']['end'], other)['score'])


def run():
    h = book.replay(strict=False)
    a = compare(h, 1, 'x<5 and y<9 and x!=2')
    b = compare(h, 2, 'x<5 and x!=2')
    require(a == dict(area=36,hits=15,score=129,removed=[],added=[],later_score=18),
            'unexpected P2 view')
    require(b == dict(area=40,hits=18,score=18,removed=[42,52,72,82,92],
                      added=[30,54,73,74,90],later_score=27), 'unexpected P3 view')
    require(all(i%10 != 2 for i in h['01-P2']['view']['fruit']), 'column not empty')
    return a, b


if __name__ == '__main__':
    for result in run():
        print(result)
