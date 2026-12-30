"""Rebuild counts and check the source of stale predictions independently."""
from collections import Counter
from csv import reader
from hashlib import sha256
from pathlib import Path
import study

ROOT = Path(__file__).resolve().parent


def check(value, label):
    if not value:
        raise ValueError(label)


def audit():
    for seed in range(32):
        warm, stream = study.orders(seed)
        check(min(Counter(k for k,h in warm)[k] for k in range(8)) >= 2, 'cold key')
        for start in range(0,256,64):
            check(len(set(stream[start:start+64])) == 64, 'permutation')
        prior = Counter(warm)
        for world, limit in [('sparse',2), ('dense',7)]:
            expected = set()
            for k in (1,6):
                changed = [i for i,(j,h) in enumerate(stream[:64]) if k == j and h < limit]
                expected.update(i for i in changed[1:] if prior[stream[i]] >= 2)
            actual = {i for i,_,row in study.events(seed,world,'replay') if row[5]}
            check(actual == expected, (seed,world))
    # Equal summaries, different detailed histories. Same trigger order.
    for policy in ('erase','replay','carry'):
        answers = []
        for hist in (2,3):
            model = study.Interface(policy)
            for _ in range(2):
                model.observe(1,hist,1)
            model.observe(1,0,0)
            answers.append(model.predict(1,2))
        check(answers == {'erase':[None,None], 'replay':[1,None], 'carry':[1,1]}[policy],
              'retention')


def main():
    for name, digest in {
        'PLAN.md':'5714d49ac134d67aac9b5cbaa32e87247be41dab9fd6a8448fc6ce6ee1354d0c',
        'study.py':'2491cd479ecf14481b97d3c26714c6385499b659b845f2471cbc5e58f8a3a2d9',
        'results.csv':'1e5be4c4f5f91c2ece1cd9b56adaf241756202c651926aba849eed0206f0575e'
    }.items():
        check(sha256((ROOT/name).read_bytes()).hexdigest() == digest, name)
    data = study.compute(range(32))
    check(data.encode() == (ROOT/'results.csv').read_bytes(), 'replay')
    rows = {}
    for w,p,s,*values in list(reader(data.splitlines()))[1:]:
        v = tuple(map(int,values))
        rows[w,p,s] = v
        n = dict(all=8192, round1=2048, later=6144, round4=2048, initial=32,
                 first_flip=0 if w=='stable' else 64)[s]
        check(sum(v[:3]) == n and v[4]+v[5] == v[1] and not v[6], (w,p,s))
        if s == 'first_flip':
            check(v[1] == n, 'first mismatch')
    for p in ('replay','erase'):
        v = rows['sparse',p,'all']
        check(v[1] < rows['sparse','frozen','all'][1] and
              v[0] > rows['sparse','stop','all'][0] and
              rows['sparse',p,'round4'][0] == 2048, p)
    audit()
    print('OK: 32 seeds, 5 worlds, 5 policies, 150 rows, stale-error locations and memory test')


if __name__ == '__main__':
    main()
