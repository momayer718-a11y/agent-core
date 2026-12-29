"""Read-only, offline evidence checks. Use --full to also regenerate all artifacts."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import sys
import time
import xml.etree.ElementTree as XML

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
MANIFEST = {
    'BRUSH.md': '04e8c82de667e8c0ddd742a20cbbe05bbae1998ef51deb41584464ca9039ef82',
    'BRUSH_PLAN.md': 'f7f03afe0ceb6c0fcb103f8dc652f015c2d559d50d2f7a8bf183698fe0f55294',
    'CORRECTION.md': 'efd58abbc22d8d5cd47e29e247650e740140946fddd7308525b49d1527a6f68e',
    'DATA.md': '8ddb10b6b014e0779b5c7e881f09510b44bc39daea04926333f880bee0d56ce7',
    'ERASURE.md': '840281a0bf7c347a44febe1a48fcf0e6308272e6682f8f6a7045ea2c62c81fd6',
    'ERASURE_PLAN.md': '852b8a3430e061d59f8824b5c487816f9d45347b9a013b66d4b9ebe6f3135a0b',
    'FAULT.md': '265dca649bb0f42ace5ee84686398eab439795f8fb0baddfa6646fffce0bc442',
    'FAULT_PLAN.md': 'a76f0212eb2f3b741030a82c22fc377a65f3eae9407f65aa6359f90ec3b939ff',
    'PIVOT.md': '4ffea47bdc759980e2a185d362e6c2fb6f1b23d39bf3dd9ab0d0936ad6bfcf10',
    'PLAN.md': '24031fb793a1de02741b323ab6c4c4392e61817a501fee1053ff473c09e00545',
    'REPORT.md': 'b27e8afcfe49a5444bb1ebcf59e23fced89f1780ea0d005b30bc8de3f55b92af',
    'SERVICE.md': 'dde12922212a9800c3082abe9579c9b65130fbe8246fb52124334b89b4f2237d',
    'after1.tsv': '1853b5450d6f6f9204463bceef85706d66c4bca4ca9ae64cebe64a7bc831a643',
    'arbitrary.tsv': '5b1f4a8714e3cd28686de2a9e82d64346c17da565ba11bf9d614fc49a8880209',
    'before1.tsv': '3e7aa1d659154e95b7e23c5ffacc92831f1d47450e5c35317784d19983ff4243',
    'brush.py': '62f8cf7e5e2a90c7abc7c667a01292fd6a823fc23521b27ab616082c2891ec37',
    'brush.tsv': '198020666406ea34313039e114a912b7facd18ddf66be769917dc1218dc25a45',
    'calendar.svg': 'ec7f5e815f5a01d5312695247b10166b069740f56f222541089539f8ecdef0b1',
    'check.py': '820c45bb62a42c23f73b22949b3e8705ecf908cc47059395f38b35cbe8121ae2',
    'check_change.py': '4a8d04c897665eb3c209e32ad41a618913149a022f4d9c8970f62186244f0ed5',
    'counts.tsv': 'd94fdbf75c05d51e90e8ae65da4d747bddacbe3c368007ea3252a52685fbd1db',
    'erase.py': '0ec5d28d080d18cb0db295d3a330ba6d4e31ce0c6b79c18c3e5a11ca27745f5c',
    'example1.tsv': 'bbbe98626db43bc7d34c567879caf7a40450ef65b9a8c5b26f604dc5301b696a',
    'fault.py': '0aaa53fa6a9154b1c603f24b6c5e1895e075f893fcf141f43ba99e51e2a7a534',
    'faults1.tsv': '9ecbff6007dcbddb034640b5193c7bee1ee522fc1f3f3d29447b494e9f5fddaf',
    'figures.py': '834e1ee38235991dbb085e68fa4fe714be1e1d65eed5bab566b7d5166dc4e411',
    'graphs.tsv': '0ccde4876bfff4be1d9439beddb3364f28cbca11a678a46fa242b35d5936e870',
    'initial.py': 'a0ad4f2609c133ede8bb6e1139f45d6ebb3daec7cdccb432d1df930039b0ae24',
    'initial.tsv': '69df43dd9cdda2424a613f702491925563126d1de52ec03f943d0b7926a5cd3b',
    'inverse1.tsv': 'b5c5cce35bcbe831781d3593cf491dedc7429be1b27a08e831b73493287dfc63',
    'learning.svg': '963e3ccb1587940d46a381cbf04b948b74df9feb74cde771b77725bba8db33eb',
    'limits1.tsv': 'c3908e3164ed529b1aca32d092fb6b1c3665680a3b657870ee74579d51f608d3',
    'merge1.tsv': '4acc22e89cb26068b497a4e1b8286e58b2e85d1cb543ae743fbef79f0b425a11',
    'observer.tsv': 'c4c7d190fb910d4725b87c785ac475cc2d87b972fa98b1b175aebab201606d3f',
    'orders.tsv': '149faa158c7b94d28fac451cc08ab5ecf66a0366cdee483e03f19cf4f1fd40b8',
    'plate.py': 'baa56b6273ba11447931eb65292d313dc52e373f97478eabba7a6379dbed3e16',
    'steps.tsv': '2e7be44a16c8cdb07f7fafab9b39fbdb5f97d992008c0edb07a3189b388737b7',
    'tail.tsv': '531615cdf8448f74cfcf75527a23864427f5973dd9deb4b94fc0fe3c41d14620',
    'tails.py': '37e9c102d9c4b1173d8b364ac7cabb9ce42d5787e1d6cf4315a683f2cd09815e',
    'twin.svg': 'a6fe09e5532da7c2d40a31e5ff13e56dc1f286dd711fc10e1ac377710fd3f8a7',
    'use.py': 'b43ed97e751a2f7320f465f02b866ea4368fd123684359da91c536d4dec954b1',
    'window.svg': '82b5dd0ae35844f082477718bbdf3fae7af17705936ca4f370f0428f821ae17d',
}


def integrity():
    if not __debug__:
        raise SystemExit('Assertions are required. Omit optimization flags.')
    assert not (ROOT/'verify.py').is_symlink()
    assert not {f.name for f in ROOT.iterdir() if f.name not in MANIFEST and
                f.name not in ('verify.py','__pycache__') and not f.name.startswith('.')}, 'Isolate this directory.'
    links = 0
    for name,stamp in MANIFEST.items():
        path = ROOT/name
        assert path.is_file() and not path.is_symlink(),name
        raw = path.read_bytes()
        assert len(raw)<4000000 and sha256(raw).hexdigest()==stamp,name
        if name.endswith('.svg'):
            pic = XML.fromstring(raw)
            assert pic.tag.endswith('}svg') and not any(a.tag.endswith('}script') for a in pic.iter())
        if name.endswith('.md'):
            for url in re.findall(r'\[[^]\n]*\]\(([^)\n]+)\)',raw.decode()):
                page,part,pos = url.partition('#')
                assert page in MANIFEST or page=='verify.py',(name,page)
                if part:
                    assert re.fullmatch('L[0-9]+',pos)
                    assert 0<int(pos[1:])<=len((ROOT/page).read_bytes().splitlines())
                links += 1
    print('Checked',len(MANIFEST),'companion files and',links,'internal references.',flush=True)


def totals():
    from check import get, indexed
    hist = {}
    for law in ('cap','drop'):
        a = []
        for r in get('counts'):
            if r['law']==law:
                a.extend([r['rows']]*int(r['combinations']))
        assert len(a)==63840 and sum(x[2]=='2' for x in a)==35457
        hist[law] = Counter(a)
    assert hist['cap']['012']==0 and hist['drop']['012']==1530
    live = list(get('orders'))
    assert Counter((r['arm'],r['status']) for r in live)=={
        ('both','ok'):62,('both','tie'):9118,('dry','tie'):9180,
        ('in','tie'):8842,('in','wrong'):338,
        ('out','ok'):746,('out','tie'):8419,('out','wrong'):15}
    assert sum(r['firstOff']=='0' and r['arm']=='both' and r['status']=='ok' for r in live)==1
    assert sum(r['arm']=='out' and r['period']==r['equalRows'] for r in get('tail'))==727
    assert [(r['n'],r['h'],r['cycle']) for r in list(get('steps'))[6:10]]==[
        ('6','420410410','0'),('7','104104104','1'),('8','041041041','1'),('9','410410410','1')]
    goals = list(get('limits1'))
    assert Counter(r['R'] for r in goals)=={'0':21285,'1':146,'2':20,'3':1}
    assert len({r['h'] for r in goals if int(r['R'])>=1})==24
    for level,nmat in [(1,45),(2,10),(3,1)]:
        assert len({(r['p'],r['H'],r['B']) for r in goals if int(r['R'])>=level})==nmat
    graphs = list(get('graphs'))
    def sums(rows,fields):
        return tuple(sum(int(r[k]) for r in rows) for k in fields.split())
    assert sums(graphs,'nodes arcs initial recurrent forced distinct')==(21773,47279,1955,1272,8564,7756)
    key = 'g x r c'
    actions = indexed('faults1',key)
    after = indexed('after1','g z')
    tags = Counter(tuple(r[k] for k in ('must','swap','tie','other')) for r in actions.values())
    assert tags=={tuple(k):n for k,n in [('1100',3926),('0110',3447),('0101',760),('0010',431)]}
    assert all(r['old']==r['loop']==r['fair']=='0' and r['instant']==r['must'] and r['tie']==r['nextTie']
               for r in actions.values())
    assert Counter(after[r['g'],r['z']]['rank'] for r in actions.values())=={'0':3926,'1':3818,'2':774,'3':46}
    observed = list(get('observer'))
    assert sums(observed,'normal errors seen bad shared ambiguous known nodes')==(
        4282,8564,108810,93384,5472,8208,2736,20705)
    inverse = indexed('inverse1',key)
    limits = indexed('merge1',key)
    assert actions.keys()==inverse.keys()==limits.keys()
    assert all(v['wrong']==v['plainWrong'] and v['normal']==v['plainNormal'] for v in inverse.values())
    resolution = Counter()
    for k,r in inverse.items():
        assert '012' in r['wrong'].split(',')
        pair = r['normal']!='-',',' in r['wrong']
        resolution[pair] += 1
        assert (limits[k]['shortest']=='0')==pair[0]
    assert resolution=={(False,False):7760,(True,False):402,(False,True):402}
    assert Counter(r['ends'] for r in limits.values())=={'S':4686,'ST':3447,'T':431}
    assert Counter(r['longest'] for r in limits.values())=={
        '0':402,'1':2037,'2':3380,'3':1838,'4':476,'-':431}
    assert all(r['mismatch']=='0' for r in get('example1'))
    assert limits['90','0','1','0']['longest']=='4'
    print('Published totals and the corrected four calendar entries agree.',flush=True)


def local_inequalities(groups):
    # Audit the prerequisites of the no-return argument without changing the study.
    for (p,H,i,j,B,w),d in groups:
        M,N = min(p,B+1),min(H,B+1)
        assert 0 < min(j,w) and N <= H-p+min(j,w)
        assert 0 <= H-p < M-i <= p
        def fade(a,k):
            for _ in range(k):
                a = min(B,max(0,a-1))
            return a
        for t in (w,j,1,i):
            series = [fade(u,t) for u in range(H+1)]
            assert series == sorted(series)
            if t in (w,j):
                assert max(series) <= H-p
        for u in range(H-p+1):
            assert u < p <= u+p <= H
            assert p+fade(u+p,i)>H
            assert fade(u,i)<=H-p
    assert len(groups)==189
    print('Local inequalities for the no-return argument checked in all 189 strata.',flush=True)


def rebuild():
    import initial,use,tails,brush,fault,erase,figures
    left = {n for n in MANIFEST if n.endswith(('.tsv','.svg'))}
    for job in (initial,use,tails,brush,fault,erase,figures):
        material = job.tables()
        for name,s in material.items():
            assert name in left and (ROOT/name).read_bytes()==s.encode(),name
            left.remove(name)
        print('Regenerated',job.__name__,len(material),'files',flush=True)
    assert not left,left
    print('Rebuilt 16 tables and 4 figures byte for byte.',flush=True)


def main():
    if sys.argv[1:] not in ([],['--full']):
        raise SystemExit('Usage: python3.14 -B verify.py [--full]')
    start = time.monotonic()
    integrity()
    import check,check_change
    groups = check.inspect()
    local_inequalities(groups)
    check_change.inspect(groups)
    totals()
    if '--full' in sys.argv:
        rebuild()
    print('PASS',round(time.monotonic()-start,2),'seconds',flush=True)


if __name__=='__main__':
    main()
