"""Read-only checks. Run in a directory containing only this study."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
from csv import reader,DictReader
from xml.etree import ElementTree
import re
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
BASELINE = 'e08abc536e6cea952ad0fc25bf9df87314d68e829900c6920aa14a00323a7d88'


def files():
    sums = {}
    for line in (HERE/'SHA256.txt').read_text(encoding='utf-8').splitlines():
        key,name = line.split('  ')
        assert re.fullmatch(r'[a-zA-Z0-9_]+\.(md|py|csv|svg)',name) and name not in sums
        path = HERE/name
        assert path.is_file() and not path.is_symlink()
        data = path.read_bytes()
        assert len(data)<4000000 and sha256(data).hexdigest()==key,name
        sums[name] = key
    assert len(sums)==34 and sums['baseline.csv']==BASELINE
    assert set(p.name for p in HERE.iterdir() if p.suffix in {'.csv','.py','.md','.svg'})==set(sums)
    count = 0
    for name in sums:
        if name.endswith('.csv'):
            with (HERE/name).open(encoding='utf-8',newline='') as stream:
                table = reader(stream)
                head = next(table)
                assert len(head)==len(set(head))
                for cells in table:
                    assert len(cells)==len(head) and all(cells),name
                    count += 1
        if name.endswith('.md'):
            text = (HERE/name).read_text(encoding='utf-8')
            for target in re.findall(r'\]\(([^)]+)\)',text):
                assert target in sums or target=='SHA256.txt',(name,target)
    assert count==42830 and sum(name.endswith('.csv') for name in sums)==18
    print('manifest passed, 18 tables,',count,'data rows',flush=True)
    return sums


def diagrams():
    import draw
    for name,svg in draw.figures().items():
        assert (HERE/name).read_bytes()==svg.encode()
        xml = ElementTree.fromstring(svg)
        assert all(n.tag.split('}')[-1] in {'svg','title','desc','rect','line','path','text','circle'}
                   for n in xml.iter())
    print('two figures reproduced',flush=True)


def original():
    import passive,forks,scaffold
    count = 0
    for module in (passive,forks,scaffold):
        for name,data in zip(module.FILES,module.records(),strict=True):
            assert data.encode()==(HERE/(name+'.csv')).read_bytes(),name
            count += data.count('\n')-1
        print('integral replay',module.__name__,count,'rows so far',flush=True)
    assert count==42830


def records(name):
    with (HERE/(name+'.csv')).open(encoding='utf-8') as stream:
        return list(DictReader(stream))


def evidence():
    cases = records('cases_a')+records('cases_b')
    main = [z for z in cases if z['cohort']=='open']
    a = Counter((int(z['lock_time'])>=0,bool(int(z['new_flow'],2))) for z in main)
    assert a=={(True,True):1020,(True,False):396,(False,True):48,(False,False):1416}
    assert sum(z['locked']==z['wiring'] for z in main)==1872
    assert sum(z['first_load']=='-1' for z in main)==144
    assert all(z['unique_time']==z['lock_time'] for z in main)
    prev = [z for z in cases if z['cohort']=='settled']
    assert len(prev)==11628 and all(z['lock_time']!='-1' for z in prev)
    assert sum(int(z['active_error'])>int(z['smooth_error']) for z in prev)==192
    same = [z for z in main if z['start']==z['store']]
    assert len(same)==480 and sum(z['lock_time']!='-1' for z in same)==24
    assert sum(z['first_new']!='-1' for z in same)==12
    links = records('links')
    far = [z for z in links if z['far']=='1']
    assert len(far)==len({tuple(z[k] for k in ('frame','wiring','start','store')) for z in far})==444
    assert all(z['batch']=='first' and z['store']!=z['start'] for z in far)
    strong = [z for z in far if z['strong']=='1']
    assert len(strong)==288
    def count_origins(group):
        return len({(z['frame'],z['wiring'],z['start']) for z in group})
    assert (count_origins(far),count_origins(strong))==(156,108)
    assert count_origins([s for s in main if s['lock_time']!='-1'])==456
    assert count_origins([s for s in main if s['first_new']!='-1'])==342
    assert Counter((z['frame'],int(z['u'])-int(z['t'])) for z in far)=={('A',2):432,('B',3):12}
    events = records('events')
    for batch,amount,reverse in [('first',3408,624),('later',4620,1800)]:
        selected = [z for z in events if z['batch']==batch]
        assert len(selected)==amount
        assert sum(z['full_F']<z['full_G'] for z in selected)==reverse
        assert not any(z['full_F']>z['full_G'] for z in selected)
    contrasted = [r for r in records('contrasts') if r['same_frame']=='0']
    shared = [r for r in contrasted if int(r['other_shared'])]
    exact = [r for r in shared if int(r['identical_family'])]
    assert (len(contrasted),len(shared),len(exact))==(870,336,240)
    for group,n,k in [(shared,174,12),(exact,126,0)]:
        assert sum(int(z['common_doubt'],2)>0 for z in group)==n
        for key in ('lost','gained'):
            assert sum(int(z[key],2)>0 for z in group)==k
    assert all(z['old_full']==z['new_full'] for z in exact)
    print('reported contrasts passed',flush=True)


def main():
    if not __debug__:
        raise RuntimeError('run with assertions enabled')
    if sys.argv[1:] not in ([],['--original']):
        raise SystemExit('python3.14 -B verify.py [--original]')
    before = files()
    diagrams()
    evidence()
    if sys.argv[1:]:
        original()
    else:
        import audit
        audit.check()
    assert files()==before
    print('PASS',flush=True)


if __name__=='__main__':
    main()
