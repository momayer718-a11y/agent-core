"""Read-only verification. Use --both to repeat the original enumeration too."""
from collections import Counter
from csv import DictReader
from hashlib import sha256
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
DIGESTS = {
    'CHECKS.md': 'b8f0c95634bff8a3051d8e10d242c48eb6e843dbb5d72dc08a223d41e4e7b9a3',
    'EFFECTS.md': 'a25a28193576a60f72855a13b4956b59511c16245d4d4c550bc95098bb1422db',
    'PIVOT.md': '7053498b12e29e71eaf3f172e434bdf02cb2156fb66fc43941bed3b937a776ff',
    'PLAN.md': '512bd4afb6ae5415310b250e77ba0b99f8ebbfd30903744b4c79aeee2e34ab71',
    'PROOF.md': '50fde1c5e3e590df26b54745de1d085884dbdfcc42cc56365baaec03027f41cc',
    'REPORT.md': '84a48a9ecafb15d49fd852d6066f74d0708dffd13b094945232c1923d1c5d8b2',
    'REVISIT.md': '78ab3ab3dfecd0e6b34003ced70f14a31e74cac8cc8cbe57890d8a0a00946f0f',
    'audit_large.py': '5dfca954e1322c4b194ae818cb77d3c359b5b55b7194c5c79353254cebfef6bc',
    'audit_proof.py': '7039f2e6f6a151a04011f53e6920ec0b471a8f25a6b98dea7376d0be82631a66',
    'audit_tables.py': '199d82956a2d69283f59b38e0bb71cffe446a746eb68dc397988319d8d08c9fe',
    'census.csv': '3f667a4e9d39d73e9c43ff11bf63758d843e824a4557b09b2619213bf05b9a3e',
    'effects.csv': '5f6b90e66668768327f92c80d0e7a1b72aea05243d9fb91c3889032be14c6986',
    'minima.csv': 'd9b8c19b2fa230cc25afb323553b52d71a4292ec8eb4dbdd965d90defbe3a3b8',
    'pulse.py': '078be1d0edbf4630983e609e98022d5dffa8446282b8062c4c2a109076a3d94f',
    'retention.csv': 'fccd6765ca0ea843e7ffcb9d7b07f46a03f22e9fcc07773e7870ad600a7760e7',
    'retention.py': '18bbeab523edc790f72818bf6de7728eecb4ac4003435669db989655747223fe',
    'revisit.csv': '60c84119871118bb0c69805fd3bb63cad5c4addf28a3ea96cb020072e6c9b174',
    'revisit.py': 'c93aff30a50f42bc430011b9668cb44e08d4d4279629642d70a8447750b83f53',
    'stages.csv': '7faae764f2d54ca26a9b5b1a26ede3a9687532f01a0fcf5b144343a3c009aca0',
    'strata.csv': '5bcfd1a05b4bb6c836cf719805b6425769014520f61765f97a96685dfbeb6f97',
    'witness.py': 'a015bf62535e61ab0e53bba1b96797347fb3ab0976eab28c811e15ba0cef79ab',
}


def require(test,detail):
    if not test:
        raise ValueError(detail)


def load():
    data = {}
    for name,digest in DIGESTS.items():
        p = HERE/name
        require(p.is_file() and not p.is_symlink(),'missing or indirect file '+name)
        raw = p.read_bytes()
        require(sha256(raw).hexdigest()==digest,'changed file '+name)
        if p.suffix=='.csv':
            data[p.stem] = raw.decode('utf-8').splitlines()
    print('Files checked:',len(DIGESTS),flush=True)
    return data


def totals(data):
    rows = list(DictReader(data['census']))
    for key,expected in {
        (2,0):(81,55,0,0,0,0,0),
        (2,1):(8192,3922,210,356,0,0,20),
        (3,0):(4096,2729,0,0,0,0,0),
        (3,1):(1171875,565567,33870,62966,58,54,9836)
    }.items():
        group = [r for r in rows if (int(r['n']),int(r['readers']))==key]
        counts = [sum(int(r['count']) for r in group)]
        for field in ('halts','immediate','ordered','last','local','whole'):
            counts.append(sum(int(r['count']) for r in group
                              if int(r[field])>=(2 if field=='whole' else 1)))
        require(tuple(counts)==expected,'first table totals')
    rows = list(DictReader(data['retention']))
    for n,expected in [('3',(58,54,40,0)),('4',(14900,13912,8076,0))]:
        group = [r for r in rows if r['n']==n]
        counts = [len(group)]+[sum(int(r[field]) for r in group)
                               for field in ('local','clear','robust')]
        require(tuple(counts)==expected,'retention totals')
        require(all(r['depth']=='1' and r['to_bit']==r['returns']=='1'
                    and int(r['max_reads'])>=2 for r in group),'retention properties')
    traces = list(DictReader(data['revisit']))
    require(Counter(r['b'] for r in traces)=={'-1':8750,'2':5992,'3':216},'delay totals')
    require(Counter(r['cached'] for r in traces)=={'keep':868,'lose':14070,'hang':20},
            'cache totals')
    require(all((r['cached']=='keep')==(r['changed']=='0') and
                (r['cached']=='hang')==(r['hang_from_zero']=='1') for r in traces),
            'cache association')


def repeat(data):
    import pulse
    import retention
    import revisit
    names = set()
    for tables in (lambda:pulse.census(True),lambda:retention.experiment(True),
                   lambda:revisit.experiment(data['retention'])):
        for name,lines in tables().items():
            require(lines==data[name],'original computation '+name)
            names.add(name)
    require(names==data.keys(),'original coverage')
    print('Original computations agree on all seven tables.',flush=True)


def main():
    if sys.argv[1:] not in ([],['--both']):
        raise SystemExit('python3.14 -B verify.py [--both]')
    data = load()
    import audit_large
    import audit_proof
    import audit_tables
    totals(data)
    audit_tables.first(data)
    audit_large.verify(data)
    audit_tables.all_rows(data)
    audit_proof.verify(data)
    if sys.argv[1:]:
        repeat(data)
    print('OK')


if __name__=='__main__':
    main()
