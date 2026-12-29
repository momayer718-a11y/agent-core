"""Read-only checks of the five experiments and all their published data."""
import os
from pathlib import Path
import re
import sys
from fractions import Fraction as F
from xml.etree import ElementTree
from zlib import crc32

if not __debug__:
    raise SystemExit('Run with assertions enabled.')
sys.dont_write_bytecode = True


def contents():
    manifest = Path('CONTENTS.txt')
    catalog = {}
    for line in manifest.read_text(encoding='ascii').splitlines():
        checksum,length,name = line.split()
        p = Path(name)
        assert p!=manifest and p.name==name and name not in catalog
        assert p.is_file() and not p.is_symlink(),name
        data = p.read_bytes()
        assert len(data)==int(length) and f'{crc32(data):08x}'==checksum,name
        catalog[name] = data
    assert catalog.keys()=={p.name for p in Path().iterdir() if not p.name.startswith('.')
                            and p!=manifest and p.name!='__pycache__'}
    for name,body in catalog.items():
        if name.endswith('.md'):
            for link in re.findall(r'\]\(([^)]*)\)',body.decode('utf8')):
                assert link in catalog or link==manifest.name,(name,link)
        if name.endswith('.svg'):
            for element in ElementTree.fromstring(body).iter():
                for key in ('x','y','width','height'):
                    if key in element.attrib:
                        assert float(element.attrib[key])>=0
    return catalog


def accounting():
    from separate import read
    dates = {int(z['evening']):int(z['worlds']) for z in read('trigger')}
    assert sum(dates.values())==8388608 and (dates[0],dates[10])==(155664,122928)
    assert sum(dates.get(i,0) for i in range(1,7))==6942720
    for name,n in [('days',8388608),('ages',6942720)]:
        group = list(read(name))
        assert len(group)==(10 if name=='days' else 5)
        for z in group:
            a = {k:int(v) for k,v in z.items()}
            assert a['worlds']==n and a['clamp_only']==0
            assert a['tp']+a['fn']==a['clamp_tp']+a['clamp_fn']==a['affected']
            assert a['tp']+a['fp']+a['idle']==n
            assert a['clamp_tp']+a['clamp_fp']+a['clamp_idle']==n
            assert a['tp']+a['fn']+a['fp']+a['tn']==2*n
        if name=='days':
            assert (a['tp'],a['fp'],a['fn'],a['clamp_tp'],a['clamp_fp'])==(
                7544944,843656,147376,3885696,4502904)
        else:
            assert (a['on_shaft'],a['clamp_on_shaft'])==(6801016,3471360)
    bills = {r['group']:r for r in read('bill')}
    assert bills['corrected']['worlds']=='3164840' and bills['corrected']['net_down']=='1745136'
    assert 'reversed' not in bills
    long = {}
    for z in read('steady'):
        c,k = int(z['C']),int(z['K'])
        v = F(z['final_shaft'])
        long[c,k] = v
        assert (v==1)==(k>=2*c) and (F(z['reversed'])>0)==(k<=2*c-2)
        assert z['clamp_only']==z['gain_street']==z['loss_shaft']=='0/1'
        assert F(z['erased'])==F(1,2)
    assert long[3,3]==F(117397,118098)
    assert sum(v<long[c-1,k] for (c,k),v in long.items() if c>1)==26
    delays = {}
    for z in read('lag'):
        c,k,d = (int(z[name]) for name in ('C','K','d'))
        p = F(z['final_shaft'])
        assert F(z['clamp_shaft'])==F(1,2)
        assert F(z['gain_shaft'])+F(z['gain_street'])<F(z['loss_shaft'])+F(z['loss_street'])
        assert (F(z['clamp_only'])>0)==(d>0)
        if d:
            assert p<delays[c,k,d-1]
        if d==1 and k==2*c:
            assert 1-p==(F(13,72) if c==1 else F(1,9**c))
        delays[c,k,d] = p
    assert len(delays)==252 and sum(p<F(1,2) for p in delays.values())==177
    wear = {}
    for z in read('wear'):
        k,d = int(z['K']),int(z['d'])
        assert F(z['plain'])==delays[3,k,d]
        assert F(z['strict'])<=F(z['only_far'])<=F(z['improve'])
        if k==6:
            assert F(z['far'])==1 and F(z['near'])==F(1,2**d)
        if k==3 and d>=5:
            assert 0<F(z['reverse'])<=F(z['harm'])
        wear[k,d] = z
    assert round(10**6*F(wear[6,7]['strict']))==512008
    ceiling = {}
    scores = {}
    for z in read('mirror'):
        k,d,r = int(z['K']),int(z['d']),F(z['r'])
        p = F(z['right'])
        top = F(z['ceiling'])
        assert p<=top==1-F(z['empty_gap'])/2
        assert F(z['empty_right'])+F(z['seen_right'])==p
        assert F(z['shaft_rate'])+F(z['other_rate'])==F(1,2)
        if r==1 and d==0:
            assert 1-p==F(1,2*3**abs(k-9))
        if r==1 and k==9:
            assert p==top==F(1,2)
        scores[k,d,r] = p
        ceiling[k,d,r] = top
    assert ceiling[6,7,1]==ceiling[12,7,1]==F(4188193,4194304)
    assert scores[9,7,0]<F(1,2)<scores[9,0,0]
    for z in read('paired'):
        d = int(z['d'])
        a,b,c,e = map(F,list(z.values())[1:])
        assert a+b+c+e==1 and a+b==scores[6,d,1] and a+c==scores[9,d,1]
        assert (c>0)==(d==7)


def verify():
    os.chdir(Path(__file__).resolve().parent)
    original = contents()
    accounting()
    import first,settle,lag,wear,mirror,figures,witness
    import check_first,check_limits,check_wear,check_mirror
    produced = set()

    def compare(files):
        for name,body in files.items():
            assert name not in produced
            assert original[name]==body.encode('utf8'),name
            produced.add(name)

    def message(s):
        print('OK',s,flush=True)

    compare({'swap.csv':witness.diary()})
    compare(figures.run())
    message('two diagrams and 138 daily rows with a physically clamped twin')
    compare(first.run())
    compare(settle.run())
    message('all finite windows and 36 eventual outcomes')
    compare(lag.run())
    message('252 delays and their reversals')
    compare(wear.run())
    compare(mirror.run())
    assert produced=={name for name in original if name.endswith(('.csv','.svg'))}
    message(f'{len(produced)} data and figure files regenerated byte for byte')
    assert check_first.audit()==(8388608,17)
    message('all ten-day order strings with mounting symmetry, first witnesses')
    assert check_limits.audit()==(279,264)
    message('independent timing equations in 279 distinct cells and 264 shortest reversals')
    assert check_wear.audit()==(10,412,16,834)
    message('independent stop mechanics, 412 joint cases and 834 daily rows')
    assert check_mirror.audit()==(26,2,185596)
    message('independent forward flow for both machines and both paired comparisons')
    assert contents()==original
    print('PASS',len(original)+1,'files including the manifest, unchanged')


if __name__=='__main__':
    verify()
