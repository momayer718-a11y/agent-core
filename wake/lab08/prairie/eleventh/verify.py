"""Offline checks. Invoke with python3.14 -B verify.py inside this folder."""
import os
from pathlib import Path
import re
import sys
from zlib import crc32

sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit('Enable assertions for verification.')


def inventory():
    listed = {}
    manifest = Path('CONTENTS.txt')
    for line in manifest.read_text(encoding='ascii').splitlines():
        check,size,name = line.split()
        p = Path(name)
        assert name==p.name and name not in listed and p!=manifest
        assert p.is_file() and not p.is_symlink(),name
        data = p.read_bytes()
        assert len(data)==int(size) and f'{crc32(data):08x}'==check,name
        listed[name] = data
    assert listed.keys()=={p.name for p in Path().iterdir() if p!=manifest
                           and not p.name.startswith('.') and p.name!='__pycache__'}
    for name,data in listed.items():
        if name.endswith('.md'):
            for target in re.findall(r'\]\(([^)]*)\)',data.decode('utf8')):
                assert target in listed or target==manifest.name,(name,target)
    return listed


def accounting():
    from independent import read
    from collections import Counter
    from fractions import Fraction as F
    from math import comb
    first,later,rounds = (list(read(n)) for n in ('first','later','rounds'))

    def sums(rows,names):
        return tuple(sum(int(z[k]) for z in rows) for k in names.split())

    assert (len(first),len(later),len(rounds))==(9,45,24)
    for r in first+later:
        k,L,H = map(int,list(r.values())[:3])
        total = int(r['total'])
        assert total==comb(k+3,3)*10**H
        assert total==sum(int(r[key]) for key in 'deviated pending0 pending1 pending2 loop'.split())
        values = [int(r[k]) for k in 'loop survives usable depends specific unbroken'.split()]
        assert values==sorted(values,reverse=True)
    assert sums(first,'total loop survives usable specific all_sites')==(1665000,27,9,0,0,24)
    pairs = Counter()
    for z in read('access'):
        pairs[z['live']+z['blocked']] += int(z['cases'])
    assert pairs=={'10':11204,'01':178356,'00':1162432,'11':313008}
    assert sums([z for z in read('layers') if z['stage']=='all'],
                'lost_cases lost_jobs gained_jobs')==(751772,1006858,278616)
    assert sums(later,'total loop survives usable depends specific unbroken')==(
        184998150000,191957472,101058434,43345542,22995194,619014,52064)
    assert sums(later,'loss_cases net_negative lost_jobs gained_jobs')==(36532,474,73608,1864338)
    assert min(int(r['H']) for r in later if int(r['specific']))==7
    assert min(int(r['H']) for r in later if int(r['unbroken']))==8
    assert sums([r for r in later if r['K']=='0'],'specific')==(128220,)
    assert sums(rounds,'selected every_service every_specific recurring continuous')==(
        619014,540591,399617,398456,11398)
    assert sums(rounds,'always_but_bypass steady_loss net_negative restart return_to_orbit')==(
        135,29981,110,0,0)
    assert all(z['period']=='1' for z in read('prices'))
    market = {(int(z['L']),int(z['H'])):z for z in read('market')}
    later_zero = {(int(z['L']),int(z['H'])):z for z in later if z['K']=='0'}
    assert len(market)==15 and market.keys()==later_zero.keys()
    assert all(int(r['specific'])<=int(market[key]['live_only']) for key,r in later_zero.items())
    assert later_zero[3,7]['specific']=='12' and market[3,7]['live_only']=='266970'
    assert [k for k,v in market.items() if int(v['live_only'])<int(v['blocked_only'])]==[(5,6)]
    for r in read('future'):
        assert F(r['net'])>0 and F(r['from1'])>0
        assert all(F(r['from'+i])<0 for i in '023')
        assert sum(F(r['from'+i]) for i in '0123')<0
    q = {int(z['q']):z for z in read('natural')}
    assert q.keys()=={2,7,20}
    for z in q.values():
        assert z['orbits']=='153'
        assert 0<F(z['reset'])<F(z['strict'])<F(z['live_only_pivotal'])<F(z['live_only'])
        assert F(z['live_only'])<F(z['blocked_only']) and 0<F(z['all_sites'])<F(z['both'])
    assert F(q[2]['per_onset'])<F(q[7]['per_onset'])<F(q[20]['per_onset'])
    assert F(q[2]['day_strict'])<F(q[20]['day_strict'])<F(q[7]['day_strict'])
    assert [round(F(q[k]['day_strict'])*10**15) for k in q]==[3375,75785,43412]
    r = q[7]
    assert [round(10**6*F(r[k])) for k in ('live_only','live_only_pivotal','blocked_only')]==[
        32967,3159,83293]
    assert round(F(r['strict'])*10**9)==1686
    assert round(F(r['strict'])/F(r['live_only'])*10**7)==512


def verify():
    os.chdir(Path(__file__).resolve().parent)
    files = inventory()
    accounting()
    import carts,cohort,delayed,rounds,market,open_market
    import exhibits,check_words,check_rounds,check_market,check_open
    computed = set()

    def match(outputs):
        for name,data in outputs.items():
            assert name not in computed and files[name]==data.encode('utf8'),name
            computed.add(name)

    def ok(label):
        print('OK',label,flush=True)

    assert exhibits.samples()==[100,214,60]
    match(exhibits.exhibits())
    check_words.clear()
    ok('374 example rows, physical interventions and six diaries')
    match(carts.opening())
    ok('first window, all nine cells')
    later,cases = delayed.later()
    match(later)
    text = cohort.serialize(cases)
    del cases
    match({'cohort.txt':text})
    ok('delayed windows, all 45 cells and 619014 qualifying histories')
    match(rounds.periodic(text))
    ok('repeat schedules, 398456 recurrent histories and interruption tests')
    match(market.markets())
    match(open_market.natural())
    assert computed=={k for k in files if k.endswith(('.csv','.svg','.txt'))}
    ok(f'all {len(computed)} data and figure files regenerated byte for byte')
    assert (check_words.cells(),check_words.costs(),check_words.covers())==(54,1045,619014)
    check_words.clear()
    ok('second calculation of order sets, gains, losses and cohort coverage')
    assert check_rounds.audit()==(619014,398456)
    ok('second calculation of joint cycles, costs and restarts')
    assert check_market.audit()==(15,675)
    ok('independent inventory and paired value equations in 15 settings')
    assert check_open.audit()==([3124]*3,200)
    ok('full stationary flow in 3124 labelled states per setting, 200 continuation states')
    assert inventory()==files
    print('PASS',len(files)+1,'files including the manifest, no changes detected')


if __name__=='__main__':
    verify()
