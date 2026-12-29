"""Read-only, standard-library audit. --both repeats the original experiments."""
from csv import DictReader
from hashlib import sha256
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
DIGESTS = {
    'ASSEMBLY.md': '1388b962ad80fa510f1ed6f878fdebcda48e5923bbd1a01b8ad11aa90373ab21',
    'CHECKS.md': 'b7ffb04dbb422f5837a194ed28ff442afcff285b239663219bd33ee50a079d27',
    'CLOCK.md': 'fa8d6c7ff01d0ad286e05acbd8bdedf94f1b32f9b0df89e08594f840a8f64ad4',
    'COST.md': 'b851a524d882b196fb0aa6e2aa726dbe3513c357add2d2db3a744c2e2de91e17',
    'PERIODS.md': '5f09804bd22724a6de2e1851e4001724365891d14ead1e20e6b9a01a477b1f15',
    'PIVOT.md': '4763d9351a84811db5cce9a32199fcf7dba3d8ca29fb34c7a30a49c53dff76d8',
    'PLAN.md': '1af3ef00f55ba82a055f27576c23cd6d21e6a363729f8208dc8f0cf8d314c713',
    'REPORT.md': '0c6248e30ca350796ecb4d0c1ec5d196eec1580b8980950d1c112938be603a18',
    'audit_graphs.py': 'cc38f6e2ccbcb9e7cdcd878a9e3c623f23fd65af535fbdf763bb839b41391e6c',
    'audit_phases.py': 'cfac09ed697fd2c5f235679ba49e60dcd70fedd2bc1e350c46252fc2dd3c18a8',
    'audit_routes.py': '1682b164249e3d698ceb5c07a125cbe7d40742162e74faeb7cd7a092089609fd',
    'audit_words.py': '3974aedff03c33491acd7330faf691ae29a3c72a2f07ff2bc4b5a6a420447119',
    'construct.py': 'eb14bab519d666ce31aedbf3c5a50fce08887702f3c47c7964654f30d3ecb366',
    'cover.csv': '806140a9491e2a2702835f9d6669d8d365a9cc1d39ee75e9ce828b1f95e8ca2a',
    'coverage3.csv': '361f1631adc2fc2389fff4d9e05a9e174b0551e6873dd2e9b29ecca77c9c8336',
    'coverage4.csv': '0ef07ebfe278b9c4e1766f27b69bd6473d1704cd3817cd7b1de080a57aaadaf9',
    'coverage5.csv': '08a59a2e3b3221e3f526f50b31cb2895092046b7cc05b09d36f89103742d4900',
    'coverage6.csv': '9691b20964645a5c8f8edcd211d215a40a9a044194817123e46b3366c14ff64f',
    'direct.csv': '129ab296eb6357330235ae420fff588c25b61c43df6144182c06b0c52772373e',
    'distance.csv': '283c25da0c9c8c6908b12d3657be8117549ab3bce3e9570b6317d1b4a90bc88f',
    'fullclock.py': '711f52878e3fd1fdd88c667b353360c5bb0fed97310538f80e2c944cccc4e63e',
    'initial2.csv': '6df3addd4565f93a26c5d1c146ed49bf0149722bf0c0ee2e5cd5457b4970280e',
    'initial3.csv': '442f56932b04830ead8f99dede1a7f4a1a6dc63030ead80bc81125fed87b17bc',
    'initial4.csv': '8dea754cab42d658c0eaa98b8e4446a6b02a4c245fdd22b4947b7c04e43f010c',
    'joint.csv': 'be65c43d48cd9345be03dd5e416078ddfaa0d6ea666b20cf0fc202d297fe6004',
    'paths.csv': '0af75d500518aec69b7792e22d3e246400cfecd1c8df330ceb3a211675aa5337',
    'pause.py': 'a16a5f9b444452e302045c776b76fd0eb0a43bc3830c53739223295fd1765dd9',
    'pauses.csv': 'cba3bcfa6724e882ada504a610dbe29303f697f954b41aec27031790436cd257',
    'periods.csv': '7c4d236a7c086c7250a567ba0e2b3bb2641c37e7af6ff0875713f0d172c74c80',
    'programs.csv': '19bd4fa954039d4adbc9532b2b425cb4298c1cbb31510b7c1983880c1c86a23b',
    'rhythm.py': 'b5871ab99b415e66a121eac93bf8ed4c3f351df7cc4311fe04d10dd5b52a4039',
    'signals.py': 'ff3476d0941d44e5d6cf7ac9e6671b6dec51cf28f01e4d57ca6f1405e2daae39',
    'witness.py': '59823f0b9571303fed40231156c60edbade6912165849c92a3d6a278c8ceb47c',
}


def require(ok,detail):
    if not ok:
        raise ValueError(detail)


def load():
    data = {}
    for name,expected in DIGESTS.items():
        p = HERE/name
        require(p.is_file() and not p.is_symlink(),'missing or indirect file '+name)
        blob = p.read_bytes()
        require(sha256(blob).hexdigest()==expected,'changed file '+name)
        if name.endswith('.csv'):
            data[p.stem] = blob.decode('utf-8').splitlines()
    print('Files and tables checked:',len(DIGESTS),len(data),flush=True)
    return data


def report(data):
    for n,one,both in [(2,8,2),(3,162,84),(4,6144,5124)]:
        init = list(DictReader(data['initial'+str(n)]))
        require(len(init)==n**(2*n),'initial denominator')
        for k,bound in [('S',one),('R',one),('B',both)]:
            require(sum(r[k][0] in 'GAP' for r in init)==bound,'first experiment')
    pauses = list(DictReader(data['pauses']))
    require(len(pauses)==112 and all(r['W']=='0' for r in pauses),'pause classification')
    for row in pauses:
        n = int(row['n'])
        k = row['mask'].count('1')
        if row['mode']=='coin':
            cut = 1 if row['bank']=='S' else n-1
            require((int(row['almost_sure'])==n**(2*n))==(k>=cut),'pause threshold')
            require(row['A']=='0','fair scheduling')
        if n==4 and k==2 and row['bank']=='S' and row['mode']=='fixed':
            opposed = row['mask'] in ('0101','1010')
            require(int(row['almost_sure'])==(12288 if opposed else 24576),'fixed control')
    values = list(DictReader(data['periods']))
    require(sum(int(r['words']) for r in values)==2097144,'word denominator')
    for n,length,word,count in [(3,3,'001',3),(4,5,'00101',5),(5,15,'000010001010011',120)]:
        result = next(r for r in values if int(r['n'])==n and int(r['full']))
        require((int(result['length']),result['first_best'],int(result['full']))==
                (length,word,count),'shortest word')
    record = {(int(r['n']),int(r['length'])):int(r['full']) for r in values}
    require([record[5,j] for j in range(15,19)]==[120,0,0,144] and not record[4,8],
            'gaps in lengths')
    require(not any(record[6,j] for j in range(1,19)),'size six')
    require([int(r['length']) for r in DictReader(data['programs'])]==[24,84,377,1457],
            'greedy lengths')
    control = next(r for r in DictReader(data['direct']) if r['n']=='2' and r['word']=='01')
    require(control['almost_sure']=='12' and control['states']=='32','small exception')


def original(data):
    import fullclock
    import pause
    import rhythm
    import signals
    compared = set()
    for operation in (signals.experiment,pause.experiment,rhythm.experiment,
                      lambda:fullclock.experiment(data)):
        for name,computed in operation().items():
            require(computed==data[name],'regeneration '+name)
            compared.add(name)
        print('Regenerated tables:',len(compared),flush=True)
    require(data.keys()==compared,'incomplete reproduction')


def main():
    if sys.argv[1:] not in ([],['--both']):
        raise SystemExit('python3.14 -B verify.py [--both]')
    data = load()
    import audit_graphs
    import audit_phases
    import audit_routes
    import audit_words
    import witness
    report(data)
    witness.verify()
    audit_graphs.verify(data)
    audit_words.verify(data)
    audit_phases.verify(data)
    audit_routes.verify(data)
    if sys.argv[1:]:
        original(data)
    print('OK')


if __name__=='__main__':
    main()
