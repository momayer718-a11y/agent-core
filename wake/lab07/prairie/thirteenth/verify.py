"""Offline verification of the disposable-ring experiments. No file writes."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import sys
import time
import xml.etree.ElementTree as ET

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent
MANIFEST={
    'DATA.md': 'a8d18d8b57e57a80187c233d7d96463b12d1d802cabdc48d294299ad850f4ea1',
    'FRAGMENTS.md': '08e824fdaa730b4cd1693a3e2d6b0272c10931857eb3bc940a5ec66a96eb44db',
    'GAPS.md': '063934a2ed597e9fb5ef06e3d5a7479823da9c83f81c143098e36d2b31e41266',
    'GAP_PLAN.md': 'b88a011a9bb6e037de395ee102c8d9b63002bde527f72953d7cce3e7bac19dd4',
    'PIVOT.md': 'd9baacfcf1e2cf0b64bd91419bb64039a0b3b36b831056aa3285f9ff90dd8635',
    'PLAN.md': '6f5eb6190f9f9eabfffea4136a74c40a313ae53876f20413766538df23ea8dfa',
    'RELAY.md': '06e9b867eb4b01930666b4ed51f7713c548b55c46c1670a802767d4771ed8a0e',
    'RELAY_PLAN.md': '991ca488a025b0666e758060f008efb9112e35579142c647bfa19ed5dbf3893c',
    'REPORT.md': '0a75d90541a1567cbfe233b8e9cdcfd862355d6faff9aac8197d7708bc1cef96',
    'WEAR.md': 'b64175bb7f2b8b6dc98bc3b9d290f43e4de6d5ce588934e4fcf3def0b4e6b8ca',
    'WEAR_PLAN.md': '2d484469847f1094e1778b2f36b60881e4da1e396da62f49d1dedff4d50373ef',
    'age5.tsv': 'e85583e0e66518b24b31ecc513cc5b3ef79355900f048a11a5b36145810e812e',
    'age6.tsv': 'db4732385dd7fa0a7aff4b403920e679512c9894a6527f032a338cb9f101f845',
    'age7.tsv': '97915d23ead5b43bc648424eccc1594918c6837e95c324aba311800e39138f1c',
    'arrivals1.tsv': 'c740795db6e2fb5c75ff8ad83650e25ea4add6f457b45f975976505b42b1a2d0',
    'audit.py': '33e81214f5fc18cda794b9365dfacc032a09c1968ac749cc7be7a56dc0fb2deb',
    'audit_relay.py': '1486bdc8cb39d4f6edec295bb38a8ea3fc2ace362c541f125a6bebb3d8fe8cbc',
    'audit_wear.py': '2155a8fb4741b1f6f8ada577f51791486ba5176cf876a55d1070beab333da035',
    'broken.tsv': '27a3347cbd7f1a883511f0ca9b5efcc5906f3ecf6d8977b0d74fdcb62f51ebd3',
    'differ.tsv': '22c9d7327a29a9192ec2ad907a57965ff54f08575509091c7ea5508725de638e',
    'families.tsv': 'f7d6b2bd9ac9fb2a5f8b3021711a3888ab61711e5a00fbdb1a2c9cb76341bb09',
    'figures.py': '53eb5f9d6c67ff248748dcb0450e81bd540a184b15332629f10206248354fcda',
    'fixed.tsv': '038919604328e38b0bb1cfda96fc470f21b7cb675427f2c46c979f0ea27e5ee5',
    'fragments.py': '48ad924d4e9cf307ee5caa19157d50264b24c6fefa6498e9bb739d02f0288132',
    'gaps.py': '14ce418d1c5c71a17286ea5639d6d029dd37654aa56b16e79c6e2fc63b5b0ee6',
    'gaps.svg': 'e3bb6c60b6ce81a4ee5792c9dcbb44dea1bdd0ce217995fef7e07dec9b9ea8f6',
    'handoff.svg': 'e63f9f8a80ecf65bad85aa702974f73691d602c0168c30f2e055bea1157e25b9',
    'laws.tsv': '07ca09382d21fba31fb047cd959d2253a559ae78bee452b9fb17a0268a62c772',
    'loops1.tsv': '9daf40ed0ed4e9c03b039b377d55dc431c12243074bce8e33cf8054926b33e41',
    'match.tsv': '7bebfc33b5c6533184ce858a99dd97c9e093bb594f6c0bcaa170a4558816731d',
    'move1.tsv': '088b641fb875a942ed00b04a322f18ea34bdf6bad53a17209ad147cf61039c71',
    'move2.tsv': 'ed60eedc581092a3a8602a73ce694682744908399fdcea8a7bb40c64096c92fe',
    'move3.tsv': '5bf0319ced1f9004eafccf1de39c1adf434a6d2a53f66d3728e13e538b7d467e',
    'move4.tsv': 'd6096fce8719e3787c87f7a1f94067111fc4d9467b8cb88bd2b63f0fb11f8380',
    'move5.tsv': 'd985b677771617116fa4e858f49c4d9113b2ee30ce2915f52e351310fa3047ab',
    'move6.tsv': '2984bfd8a6a93a5c56554fcde7d874c25ad1a6cdf9608366f0dfcd939cf157b3',
    'network1.tsv': '60b28897e8e92b8a79bfe7c1803efa682cf41d58ed3e1dbc6f95dbef480ffc9f',
    'offset.tsv': '503e2924ad915c1ac08ab26bc29731d09ebac5928a604874e4a6227a7264edd6',
    'origin.py': '010f12be379139c80e9b438dfa541171de9e94f1679b36c5246ef3cd4bc40fd0',
    'pair.svg': 'eaceb3e8a989f97d6cee56b1b6ef7d7cf6b4285bf2cadaba4f911d228d8974ec',
    'relay.py': '6b65e4a573ea1714432baa59666ccf3cfcc03e91eef838cc5ef3248bfb3b473f',
    'relay.tsv': 'af97033a948ace4cf6556ff48c0b0c3dea38a6c56e9d9166545ea212525370e3',
    'reset.tsv': '78ec8facd37c9c1194028211005da2d2408b44c2233972ddb52832bc9e47f7c8',
    'rings.py': '82490bb9deed9905c8c4aaab5d71cc7352c059e6ae8fd66c05a179a176e4c27e',
    'rings2.tsv': '25eafe2316c27ae90081585fa0e2c09e432ea226e75ac3d44bb2dd7d3e5415a6',
    'shapes.tsv': 'f5d0f05388d599be839f8b5fc28f9b9092bcb1a5250a125c6db6a6710e162815',
    'shift.svg': 'f6687c28623a2962e93aebf88a37c2acd13a733df492d77132cec5c3c413740a',
    'starts.tsv': '06455544e2b05c59872867c94628e6bea01ea15cc25fc920e9c09a4bcc828229',
    'stats2.tsv': 'cc9c4da86e18f3d41608e6487441adf00104c2117b6e8db55b55a23f05ce007f',
    'support.tsv': 'a8962f4513b28c8db2c0af42c6d5979d1a681e2eaa31c15021c9eec7a7f4d353',
    'thin.tsv': '1d823e8fdac49292aef2a01fcf132c3ad7cf81b17ab59874bf3fb851cabb6743',
    'traces1.tsv': '5f298ed0400e7e758e1c2073a0debb4f9247f7a53675bf8704ddf6eb893bd0cc',
    'traces2.tsv': '7c9340e44f1aca27806b1dd45576dfa70c6fed875ed600d28dbcb8efee1ab902',
    'traces3.tsv': '32118ca8d3052c0c93cf8825d786e7eeee3af456dfe83fc0e4100796e415b9d7',
    'wear.py': 'c7c1cf7c8916684800eca809b3ff7cd4c743146c89dbde227c1e3a9e4188b80c',
    'wear.tsv': 'a9dacb5237c06fb2314652528ae0a4cbcb1621bfd19ec8efaf894a23cd98dd79',
    'wear5.tsv': '9fa9eb43cd1a98d0fc9eff112ce7b8ef153e618dde934a2f64f610c077198cd1',
    'wear6.tsv': '9e5e1f46d498d9de35d323f266b1b069e08b692eee7e57112205f2a04c80af1e',
    'wear7.tsv': '023adf2ed8fde87f01995acac2528b7a4c2320286f891b18290a6775625d9da4',
    'weights.tsv': 'e5cd459d65f4b88f52d101f466aff6f08c66843289f11b200b50b57fb8c587be',
}


def integrity():
    if not __debug__:
        raise SystemExit('Assertions are required. Omit optimization flags.')
    assert len(MANIFEST)==60 and not (ROOT/'verify.py').is_symlink()
    assert not {p.name for p in ROOT.iterdir() if p.name not in MANIFEST and
                p.name not in ('verify.py','__pycache__') and not p.name.startswith('.')}, 'Isolate this directory.'
    total=tables=links=0
    for name,digest in MANIFEST.items():
        p=ROOT/name
        assert p.is_file() and not p.is_symlink(),name
        data=p.read_bytes()
        assert len(data)<4000000 and sha256(data).hexdigest()==digest,name
        if name.endswith('.svg'):
            pic=ET.fromstring(data)
            assert pic.tag.endswith('}svg')
            assert not any(n.tag.endswith(('}script','}foreignObject')) for n in pic.iter())
        if name.endswith('.tsv'):
            lines=data.splitlines()
            cols=lines[0].split(b'\t')
            assert len(cols)==len(set(cols))
            assert all(y.count(b'\t')==len(cols)-1 for y in lines[1:]),name
            total+=len(lines)-1
            tables+=1
        if name.endswith('.md'):
            for link in re.findall(r'\[[^]\n]*\]\(([^)\n]+)\)',data.decode()):
                f,has,line=link.partition('#')
                assert f in MANIFEST or f=='verify.py',(name,f)
                if has:
                    assert re.fullmatch('L[0-9]+',line)
                    assert 0<int(line[1:])<=len((ROOT/f).read_bytes().splitlines())
                links+=1
    assert (tables,total)==(35,642605)
    print('Integrity passed for',len(MANIFEST),'companion files,',total,'data rows and',links,'internal links.',flush=True)


def examples(laws,source):
    from audit import O, Wheel, rows, parts, kind, segments
    from audit_wear import trace,take
    def trios(h):
        return sorted((h+h)[j:j+3] for j in range(8))
    assert trios('05272525')==trios('05252725')
    q=Wheel(laws[6])
    for h,word in [('05272525','0 -1 1 1 1 S'),('05252725','0 1 -1 -1 -1 T')]:
        a,b=q.run(h)
        assert list(map(kind,a+b))==word.split()
    assert source['05224460']['part']=='nbbpp'
    assert source['05233660']['endings'][6]=='S'
    q=Wheel(laws[7])
    def evidence(h,k):
        a,i=trace(q,h,4,k)
        return [(x,''.join(map(str,e)),take(x,e,4)) for x,e in a],i
    clean,t=evidence('05224750',0)
    assert t==2 and clean[2:]==[(O,'43434343','.1.3.5.7'),(O,'34343434','0.2.4.6.')]
    regular,t=evidence('05224460',0)
    moved,u=evidence('05224460',1)
    assert (t,u)==(3,12)
    assert all(a[0]==b[0] and sorted(a[1])==sorted(b[1]) for a,b in zip(regular[:4],moved))
    assert [r[2] for r in regular[:3]]==[r[2] for r in moved[:3]]
    assert regular[3][1]=='34343434' and moved[3][1]=='34343443'
    assert (regular[4][0],moved[4][0])==('01234567','01234477')
    assert evidence('05233660',1)[1]==3 and evidence('05233660',0)[0][-1][0]=='00000000'
    p=list(parts('arrivals'))
    active=[r for r in p if r['shift']=='0']
    assert Counter((r['g'],r['anyReady']) for r in active)=={
        ('5','1'):12,('5','0'):20,('6','1'):12,('6','0'):20,('7','1'):12,('7','0'):12}
    assert sum(len(set(h))==8 for h in source)==74 and not any(len(set(r['h']))==8 for r in active)
    assert sum(6*sum(x in 'ST' for x in r['endings'][4:7]) for r in source.values())==10728
    data=list(rows('offset'))
    assert tuple(sum(int(r[x]) for r in data) for x in 'different both lost new none movedBoth'.split())==(
        1966056,84,84,108,2093508,0)
    print('Reported handoffs, failures and equal-total controls passed.',flush=True)


def rebuild():
    import origin,fragments,gaps,relay,wear,figures
    expected={s for s in MANIFEST if s.endswith(('.tsv','.svg'))}
    for task in (origin,fragments,gaps,relay,wear,figures):
        generated=task.tables()
        for name,s in generated.items():
            assert name in expected and (ROOT/name).read_bytes()==s.encode(),name
            expected.remove(name)
        print('Rebuilt',task.__name__,len(generated),'files.',flush=True)
        del generated
    assert not expected,expected
    print('Matched all 35 tables and four figures byte for byte.',flush=True)


def main():
    if sys.argv[1:] not in ([],['--full']):
        raise SystemExit('Usage: python3.14 -B verify.py [--full]')
    start=time.monotonic()
    integrity()
    import audit,audit_relay,audit_wear
    laws,source=audit.first_three()
    audit_relay.relay(laws)
    audit_wear.check_wear(laws,source)
    examples(laws,source)
    if '--full' in sys.argv:
        audit.kind.cache_clear()
        del source
        rebuild()
    print('PASS',round(time.monotonic()-start,2),'seconds',flush=True)


if __name__=='__main__':
    main()
