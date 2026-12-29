"""Read-only validation. Python 3.14 with -B. Add --full for both C++17 screens."""
from collections import Counter
from pathlib import Path
import csv
import hashlib
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def files():
    return {f.relative_to(HERE): digest(f) for f in HERE.rglob('*') if f.is_file()}


def read(name):
    with (HERE/name).open() as stream:
        yield from csv.DictReader(stream)


def numbers():
    for grid, source, seeds, lives, expected in [
        ('grid.csv','scan.csv',range(360000,376384),(16,20,24,28,32),
         '93437081837c1a0bd5def29daf49e3ea0489fc57e3c31f1b6e3e29d8daa7eab8'),
        ('screening.csv','board.csv',range(780000,845536),(28,),
         '1c00b110de85c6c7c888a93d6b290c6482ae26174fe8a248c961199db61709b6')]:
        assert digest(HERE/grid) == expected
        mass, count, ids = Counter(), Counter(), Counter()
        for r in read(source):
            life, key, seed, _, n, *rest = map(int, r.values())
            assert seed in seeds and life in lives
            ids[life] += 1
            assert ids[life] == key
            mass[life,seed] += n
            count[life,seed] += 1
        rows = iter(read(grid))
        for l in lives:
            for z in seeds:
                life, seed, eligible, kept, active, strong, every, unknown, rings = map(int, next(rows).values())
                assert (life,seed) == (l,z) and unknown == 0
                assert 144**2 >= eligible >= kept >= active >= strong >= every >= rings >= 0
                assert mass[l,z] == every and count[l,z] == rings
        assert next(rows, None) is None
    for name, mode, expected in [
        ('events.csv','paint',(76,76,50,0,0)),
        ('events.csv','push',(49,49,2,2,0)),
        ('fresh.csv','paint',(3606,2958,1829,222,82)),
        ('fresh.csv','push',(2271,2271,443,322,63)),
        ('test.csv','paint',(3888,3054,1666,349,151))]:
        batch = [r for r in read(name) if r['mode'] == mode]
        recovered = [r for r in batch if r['result'] == 'R' and int(r['dry']) >= 0]
        assert all(r['same']=='1' for r in recovered)
        seen = (len(batch),sum(int(r['dry']) >= 0 for r in batch),len(recovered),
                sum(int(r['firstnew']) >= 0 for r in recovered), sum(int(r['strict']) for r in batch))
        assert seen == expected, (name,mode,seen)
    for name, expected in [('marks.csv',(414,189,38,2)),('pulse.csv',(737,330,39,0))]:
        marks = list(read(name))
        assert (len(marks),sum(int(r['matched']) for r in marks),sum(r['normaluses']=='0' for r in marks),
                sum(int(r['dormant']) for r in marks)) == expected
    print('Cohorts, denominators and summary counts checked.', flush=True)


def run():
    if not __debug__ or sys.argv[1:] not in ([],['--full']):
        raise SystemExit('Run python3.14 -B verify.py with assertions. Optional --full.')
    before = files()
    numbers()
    jobs = ['source','replay','counter','trace','switch','gap','pulse','audit','cross']
    if sys.argv[1:]:
        jobs += ['scan','fresh','test','rebuild']
    for name in jobs:
        subprocess.run([sys.executable, '-B', str(HERE/(name+'.py'))], cwd=HERE, check=True)
    assert before == files()
    print('All requested checks passed. Files unchanged.')


if __name__ == '__main__':
    run()
