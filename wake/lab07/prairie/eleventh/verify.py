"""Offline, read-only verification. Add --full to rebuild every generated table and illustration."""
from hashlib import sha256
from pathlib import Path
import re
import sys
import time
from xml.etree import ElementTree as ET

BASE = Path(__file__).resolve().parent
EXPECTED = {
    'BALANCE.md': '5cefa468d0e1c6c90717ead02b6361323d1a7251072e8901f517a571e483d232',
    'CARGO.md': 'c7a19c38d73ef4fdec4d974c2431fca51865978dd74bf164d57a81a5044d5bc6',
    'CARGO_PLAN.md': '0eacd640ea5f9598859b76e3d319eba239cf6ac68af0acfaf2eac072ecca91b6',
    'DATA.md': '5a1a33a1fd48a46233f6357e551420d0f05938e3e5bd01c8eb4da90709ceb9c1',
    'FINAL_PLAN.md': 'b8bccb05e290b1ff0503bac42e2b2fb320e61794816377371f5c9ab3f62c01bb',
    'MATERIAL.md': 'cd6e20f20b6a3aa2d91a91a0cf4145c7d847a60056759a710b474f57431c1b2f',
    'PIVOT.md': '51ae0fc2ba5c28bc4532d3b5e29d08863ecd4897e8a26a2c52ba96a2a167aa1d',
    'PLAN.md': '092b197f8098d8664be4acd054360a83108f7d36432757fa1bd7b7bd88817b68',
    'REPORT.md': '14872ca137baa19326185c428e5959a5e76d8946c2c5b8a57705d5b8ce06e82a',
    'SHOCK.md': 'a12adfeff54f2abc284f5666eb54706a95c7e08e9825a1a738140a5366bc3cad',
    'SHOCK_PLAN.md': '9f998d68894b6a737ee705de621aed74ff60cacfda6584a4c084a00f5b2978a9',
    'absent.tsv': '1b124a6afdf71bee5872102935a6b2067983287b03fd67cc7bd56a4ea029cdfd',
    'arms.tsv': '90472177e71d725ad5f06b74a4c582087a8dfd4ecb939a7652a737d7b7c13437',
    'audit.py': 'b5052fd7c3740d6834233a156c7691f26a84d62a6932e0413eb31ca716bcaa3e',
    'audit_balance.py': 'fc6bd563f1f9485e5c59a03e416b884a02c19ba909ba0ad6896ee78ec31c4302',
    'audit_cargo.py': '64cde51b97f4616a0340f95d50a1b84b53f2ab648ac69fd022d149be65fd023f',
    'audit_old.py': '815f5c4f2ca656a8b34f8ca5f000d2f94cb6e8b32054c245f7133ee8d2b46457',
    'balance.py': '2e28499af34c890a839b577252779d9585cc70e38f98237b5204f50edfb7fa7a',
    'balance.svg': '94a61f8d4e230ec2787b21a45a50b38425b746d8a0986bb326293542db82c509',
    'cargo.py': '304ccef54190e687794f5e5eabefe377fe7f63a06e50d9d67ccb609e9a2a59b8',
    'changes.tsv': '1b1433afcc6bf8d356eda8591c45e9932cb06fa0185ba07e1cc8bf851b547358',
    'channels.py': '09b27cb84ec5d02c132f285c33f96a6c70f8b02068399a12cd03a78d66b9f5af',
    'cuts.tsv': '5b6f8cf17398ab693e924fc8466fadf41735cffeb1a7194b42a9ca81968d47d2',
    'exam1.tsv': 'ab42226c918ec730ec46ba34be1305888f1c8f87d21413d4dec9e0b7422cabca',
    'figures.py': '343307e2d72c858d8bba927237ce56049d626f9d45a308f561bc1d668590acd8',
    'fixed.tsv': 'a5a15a86f9d3042db255b8658ab76d83a18ed08ac74cf1370843ad95bd804520',
    'focus1.tsv': '457e8ba1f76f495b5d958c374a101ba4a28d10aedf812b722b3c7dd3c4341d18',
    'grid1.tsv': '9c04413e13496e8dc857688c0a6ff569e946328e727f903ad169daf8fbb3c9e6',
    'grid2.tsv': '73c6806312929adcb7d60799980881a9ab586a9722b15bf5134fe497175ba4ab',
    'input.tsv': '84f57e32f75db4a3e7746377332ab1afcea8412161838149bddf9cbbf08ce725',
    'kept.tsv': '966db64575977e736546b10503de1ac1625ff025398815f35341ce012c37b317',
    'ledger.tsv': '5c530a83006d8d0e9f66f7f178e3fd2e33114d12c8680157a8cc65c78cb1503a',
    'masks.tsv': '2c24fe7926f030b603885603e4d11576040559788b5385c0438f2d63033432f6',
    'material.py': '75d165edab727489fbc154f5eeae199091ef0156aa9fc99273b9dcd0599ce56f',
    'paired.tsv': '93b90f957ddda1e969a2470b8a0d8f485234d7ef01af53a8e8527bce61541777',
    'places.tsv': '3c28ca25c72a31778a5926f5b7f9779156c50bca14aad74e485bd48575f69c2e',
    'ports.tsv': 'dbcee03f9221a8138041a1c919ebb335ec3fbd3c4125ec91f94aaf4b47cc4069',
    'prefix.tsv': 'd6d9bb20fc1ecaf03385b4555b5b2b9d77cef6f3802bce03eb3d942e048ee2c9',
    'pressure.py': 'fd4e0861b46718d5d922202db1864f1f03f332a9a70f77f6f57d54a497f74a32',
    'proofs.tsv': 'e9b9d30f7a97388ef8401c4ff7aa94923dfa49a5a102186ae54622f054bc31c8',
    'pulse.tsv': '89521b2f096434752d8c292f165f5e9630ad71a3446219a3eda0a363844c7814',
    'reach.tsv': '7ea5e4c7c7f817db72089c1340927673ef870e7f54d24ae84389eba7fc3334e5',
    'replays.tsv': 'ac659d6aac62db1d4f1eb2daa7fa85d3500949a80af6d5666424f05dc7393e29',
    'return.tsv': 'a2144f37ac56c3a4eb1d8625b691f5d54cb7cf33a2681df073212f0f14b52e6e',
    'route.svg': '12f1a94db84e6713a998e17e93d37d3b1fb883b4274514ffd8d1a53bc846a897',
    'shock.py': 'eb942d20bf0d46e1f3b9dc91af8c388337d282f60429128240167524773a37e9',
    'sizes.tsv': 'd48b543a3ae1315a73df7cab5337195e8a22fe291a2e10f4b55bd5d190c39dee',
    'starts.tsv': '1c3ea0d0cd507fbdcd0e05ee572cffad51d4786255a45991cb1ac9ebd18209b5',
    'subsets.tsv': 'eb5dce33142d7b60344b1ffcf3ece56e68228005b5ea7af95afae9ab1efcdf1c',
    'swaps0.tsv': '0066979c53db9fe8ff37c215cb2a3fd05b7f7bf4c5ffbe8106b6d7f4b5ff8538',
    'yoke.py': '88d9a6ac83c845dd5d154441db73176ecbd03d77c69c896c0bc5fb44e62e05de',
}


def gate():
    if not __debug__:
        raise SystemExit('Verification needs assertions. Omit optimization flags.')
    allowed = set(EXPECTED)|{'verify.py'}
    assert not (BASE/'verify.py').is_symlink()
    assert all(f.name in allowed or f.name.startswith('.') or f.name=='__pycache__'
               for f in BASE.iterdir()), 'Use an isolated copy of this directory.'
    links = 0
    for name, digest in EXPECTED.items():
        path = BASE/name
        assert path.is_file() and not path.is_symlink(), name
        payload = path.read_bytes()
        assert sha256(payload).hexdigest() == digest, name
        if name.endswith('.md'):
            for dst in re.findall(r'\[[^]\n]*\]\(([^)\n]+)\)', payload.decode()):
                doc, sep, anchor = dst.partition('#')
                assert doc in EXPECTED or doc == 'verify.py', (name, doc)
                if sep:
                    assert re.fullmatch('L[0-9]+', anchor)
                    assert 1 <= int(anchor[1:]) <= len((BASE/doc).read_bytes().splitlines())
                links += 1
        if name.endswith('.svg'):
            assert ET.fromstring(payload).tag.endswith('}svg')
    print('Integrity checked:', len(EXPECTED), 'companion files,', links, 'links', flush=True)


def match(files):
    for file, body in files.items():
        assert file in EXPECTED and file not in MADE, file
        assert (BASE/file).read_bytes() == body.encode(), file
        MADE.add(file)
    print('Rebuilt',len(files),'files starting with',next(iter(files)),flush=True)


MADE = set()
sys.dont_write_bytecode = True


def claims():
    from collections import Counter
    from audit import data, index, SOURCES
    def add(rows,k):
        return sum(int(r[k]) for r in rows)
    a = list(data('return'))
    chosen = [r for r in a if r['main']=='1']
    assert len(a)==718 and len({r['initial'] for r in a})==593
    assert len(chosen)==40 and add(a,'was_once')==448 and add(a,'need')==718
    assert add(a,'strong')==0 and add(chosen,'phases')==482
    assert sum(r['u_wet']=='all' for r in chosen)==37 and all(r['u_wet']!='none' for r in a)
    assert [r['id'] for r in a if r['both']=='1']==['21577']
    assert sum(int(r['u_repeat'])>0 and r['v_repeat']=='0' for r in a)==81
    assert sum(r['u_repeat']=='0' and int(r['v_repeat'])>0 for r in a)==53
    pulses = [r for r in data('pulse') if r['main']=='1']
    assert [add(pulses,k) for k in ['once','delay','only_m','away']]==[0,40,1,40]
    old = [r for r in data('swaps0') if r['trial']=='first' and r['price']=='1']
    assert Counter(r['sign'] for r in old)==dict(gain=1,loss=3,hit=66,miss=50)
    for mode,counts in [('input',[28326,18408,744]),('kept',[312,104,116])]:
        records = [r for r in data(mode) if r['id']!='37920' and r['exit']=='closed' and r['fixed']=='0']
        assert [len(records),sum(r['diff']=='loss' for r in records),add(records,'total')]==counts
        assert all(r['diff']=='hit' for r in records if r['total']=='1')
    pairs = [r for r in data('paired') if r['scope']=='main']
    assert Counter((r['misses'],r['joint']) for r in pairs)=={
        ('1','both'):464,('1','neither'):18,('2','both'):415,('2','neither'):59,('2','tape'):8}
    assert Counter(r['intact'] for r in pairs)['live']==17
    assert Counter(r['intact'] for r in pairs)['tape']==10
    f = index('focus1','n t')
    assert len(f)==2984 and len({k[0] for k in f})==1324
    steady = [r for r in f.values() if r['gaps']=='0']
    assert len(steady)==64
    assert Counter(r[z+str(c)] for r in steady for z,c in SOURCES)==dict(Z=204,Y=132,z=24,p=16,S=8)
    tests = list(data('exam1'))
    assert len(tests)==1382 and add(tests,'period')==7970
    for mask,one,all_,positions in [(1,514,268,2470),(2,1078,1074,4414),(4,408,334,2750),(7,240,236,1208)]:
        counts = [sum(int(z)&mask==mask for z in r['bits']) for r in tests]
        assert (sum(bool(x) for x in counts),sum(x==len(r['bits']) for x,r in zip(counts,tests)),
                sum(counts))==(one,all_,positions)
    strict = [r for r in tests if set(r['bits'])=={'7'}]
    assert len(strict)==236 and len({(r['n'],r['t']) for r in strict})==160
    assert add(strict,'period')==1204 and all(r['uses']=='1' for r in strict)
    blocks = {r['n'] for r in strict}
    sides = {r['n']:r['m'] for name in ['grid1','grid2'] for r in data(name) if r['n'] in blocks}
    assert len(sides)==102 and all(sides[r['n']]==r['source'] for r in strict)
    reverse = Counter(f[r['n'],r['t']]['LR'.replace(r['source'],'')+r['C']] for r in strict)
    assert reverse==dict(Z=132,A=40,z=40,S=24)
    assert Counter(r['C'] for r in strict)=={'4':80,'6':80,'8':76}
    assert all(f[r['n'],r['t']][r['source']+'8']=='A' for r in strict if r['C']=='4')
    prefix = list(data('prefix'))
    assert Counter(r['result'] for r in prefix)==dict(A=12,z=2256)
    assert sum(r['result']=='z' and r['once']=='1' for r in prefix)==236
    assert sum(r['result']=='z' and r['cycle']=='1' for r in prefix)==1204
    fixed = [r for r in data('fixed') if r['same']=='0']
    assert len(fixed)==26160 and sum(r['result']=='Y' for r in fixed)==2456
    exact = [r for r in fixed if r['total']=='1']
    assert len(exact)==704 and sum(r['state']=='0' for r in exact)==384
    assert all((r['net'],r['move'],r['wet'],r['result'])==('1','1','1','Y') for r in exact)
    for step in '123':
        g = [r for r in data('reach') if r['level']==step]
        assert len(g)==236 and all(r['status']=='ok' and r['dry']==r['unused']=='0' for r in g)
        assert [sum(int(r[k])>0 for r in g) for k in ['off','viable','recurrent','gaps']]==[
            84,80,80,16 if step!='3' else 0]
    changed = list(data('changes'))
    assert not add(changed,'prices')
    assert Counter((r['kind'],r['move'],r['result']) for r in changed)=={
        ('first','1','z'):80,('phase','1','z'):104,('phase','0','z'):24,('phase','1','Y'):64}
    print('Reported denominators and reversals checked.',flush=True)


def main():
    if sys.argv[1:] not in ([],['--full']):
        raise SystemExit('Usage: python3.14 -B verify.py [--full]')
    start = time.monotonic()
    gate()
    import audit, audit_old, audit_cargo, audit_balance
    audit.hydraulic_checks()
    print('Independent pressure and mass checks passed for 64 masks and 192 loads.',flush=True)
    audit_old.inspect(True)
    study = audit_balance.Study(True)
    audit_cargo.inspect(study.pair)
    study.finish()
    claims()
    if '--full' in sys.argv:
        import pressure,material,yoke,shock,cargo,balance,figures
        for module in (pressure,material,yoke,shock,cargo,balance,figures):
            match(module.tables())
        assert MADE=={k for k in EXPECTED if k.endswith(('.tsv','.svg'))}-{'starts.tsv'}
        print('All 25 derived tables and 2 figures match byte for byte.',flush=True)
    print('PASS',round(time.monotonic()-start,2),'seconds',flush=True)


if __name__=='__main__':
    main()
