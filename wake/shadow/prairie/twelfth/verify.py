"""Read-only verification of the twelfth study, using the Python standard library."""
import argparse
import hashlib
from csv import DictReader
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
DIGESTS = {
    'BIT.md': 'bd3eedc8dc26e8a7197fe616e19218926151c77a81ad2239f967f838b7117926',
    'BLIND.md': 'fa1c6962b9f44f5bcb9aca7883e63812592ae41539ee263e809d430c6d52f3c8',
    'CHECKS.md': 'b8e570bafdb15b7c89b07f2009dcf33fe626a7e455eefb970cba62d5c63ae3b0',
    'ORDER.md': '2c78f76a5d307bff8b341eab22d5795e6fbeaeb9ff3dbe836cd6fad807961659',
    'PIVOT.md': '1b784f5c000a323bbd188a0a13985595d579e35f9acd6a842067164379192155',
    'PLAN.md': 'bd2c6973d097b5061a1628789f3d6e2419fd35d0dca49b39d1713eb10567369d',
    'REPORT.md': 'af4a1effba68d627a4a7c63bae1d82fb3c49726bec4a45dbb159b3509211f002',
    'TAPES.md': '40606a98ef6630b3ce3ad5c8a3035074389f5f6a665b7debc4f669fbd5df36bf',
    'audit_construction.py': 'f6690fd2130335b3ee032f7dfa9dd7f8db3306cccc8b44137102bdee8ba261db',
    'audit_menus.py': '588e68f7abdcb9aa543c7bff9e5615150ec0bafe6965db774dee75c427ee366a',
    'audit_physical.py': '1bc419661025e9ba2f5a81617735b3cfd2ec6b9d1b71d4ab99e56544cc59b87e',
    'audit_rules.py': '3f86076cdbb8a546626036d669ff2d882c3ac3b1706a6fe8548b0d0b0dc3fdbe',
    'controls.csv': 'b28f401af749e5b56a42955d2af0f08eec96336aeaec1f6e69704986e7bd2358',
    'counts.csv': '84b0c5d0400cfe2c31ee637ab1ab44518c8d060b398e7aeea9ac764afc571fa6',
    'distance.csv': '277a388376ff166f452bf338bef46d98161858b4d375950fa7bdd8817ca836d0',
    'first.csv': 'fc228c8f83775a3eb853b8e78ea2b18c8dc5d6b804733c71a2b301fbdc7e6a31',
    'first.py': '36cad6dea8240553e7488911a434c3d97afd805eb9e6f461fbd5407331006fac',
    'fixed.csv': 'cf9c7104687937b01e5c2c1471fe2c4f4195f2b132d11cf0924cc0ded491b079',
    'menus.csv': '22c445c693cdd8b0b5363717c23589386252e1a1abb07b11ab9d462d22d621dc',
    'menus.py': 'bfef375ccdf06c149ab4fb9cf1a3da912a0c5401f70c9f6ca5657fbd4e5da65f',
    'round_distance.csv': '12ad95c13d1e34e1642402fb1bd17eaaf0dd731c7941d7ac903288b987bc0642',
    'rounds.csv': 'cb2f9a4bcc6d798be666e40e2a3423a3d001a4d0bb7f809f5c2dbe968bf93c37',
    'rounds.py': 'b13c6710afde1fe22d1ddec6051775cb125de493221d2e010099341a8e6b99f1',
    'segments.csv': '41973f30693920974ad79750fee61342af622e7f6e321d6a877b7fb81c88a71f',
    'tapes.csv': 'e32fa6b3548a580af527e6d8e5e43ac6a6fa74859cf10f8a068be658618b6e37',
    'teach.py': '0f2f52a25bdfe462becba7cc7672c9482012069ef16f0d69920b8c7058eebb2c',
    'witness.py': 'eb5d1f1c17c1c95dc4338da5dfd03ba6fe90be58aadb9782ad033e6a5964746b',
}


def require(ok,message):
    if not ok:
        raise ValueError(message)


def read_tables():
    tables = {}
    for name,expected in DIGESTS.items():
        path = HERE/name
        require(path.is_file() and not path.is_symlink(),'missing or linked file '+name)
        raw = path.read_bytes()
        require(hashlib.sha256(raw).hexdigest()==expected,'digest mismatch '+name)
        if path.suffix=='.csv':
            tables[path.stem] = raw.decode('utf-8').splitlines()
    require(len(tables)==10,'incomplete data set')
    print('Verified',len(DIGESTS),'files and',sum(len(t)-1 for t in tables.values()),
          'data rows.',flush=True)
    return tables


def claims(data):
    def rows(key):
        return list(DictReader(data[key]))
    def group(table,n):
        return [r for r in table if int(r['n'])==n]
    first = rows('first')
    rounds = rows('rounds')
    fixed = rows('fixed')
    require(sum(int(r['states']) for r in first)==8483968,'initial denominator')
    require(sum(int(r['states']) for r in rounds)==2121632,'round denominator')
    require(sum(2*int(r['n'])**(2*int(r['n'])) for r in fixed)==50473920,'fixed denominator')
    common = shared = None
    for n,want in [(2,(36,6,28,24,20)),(3,(16,0,10,2,0)),(4,(16,0,10,0,0))]:
        tier = group(first,n)
        qualified = group(rounds,n)
        winners = {r['cea'] for r in tier if r['states']==r['almost_sure']}
        shuffle = {r['cea'] for r in qualified if r['states']==r['almost_sure']}
        require({r['cea'] for r in qualified}==winners,'selection for rounds')
        totals = (len(winners),sum(r[:2]=='01' for r in winners),len(shuffle),
                  sum(int(r['fixed_pass'])>0 for r in qualified),
                  sum(r['all_orders']==r['states'] for r in qualified))
        require(totals==want,'rule counts')
        common = winners if common is None else common & winners
        shared = shuffle if shared is None else shared & shuffle
        ref, = [r for r in qualified if r['cea']=='100101']
        require((int(ref['reachable']),int(ref['almost_sure']))==
                {2:(28,24),3:(1413,42),4:(128368,272)}[n],'flip example')
        if n>=3:
            excluded = {c for c in winners if any(c[4+i]=='1' and int(c[2+i])==i for i in (0,1))}
            require(excluded==winners-shuffle,'all-miss obstruction')
    require(len(common)==14 and len(shared)==8 and '001110' in shared,'shared rules')
    for n,k,total,identity,robust in [(2,1,56,48,48),(2,2,28,28,28),(3,1,60,6,0),
                                    (3,2,150,128,118),(4,1,240,0,0),(4,2,2760,1932,1116)]:
        choices = [r for r in group(rows('menus'),n) if int(r['k'])==k]
        require((len(choices),sum(int(r['identity_ok']) for r in choices),
                 sum(int(r['robust']) for r in choices))==(total,identity,robust),'order sets')
    last, = group(rows('tapes'),4)
    seq = last['sequence'].split('/')
    require((len(seq),seq.count('0123'),seq.count('0321'))==(495,326,169),'schedule histogram')


def original(data):
    # Only pure experiment functions are called. No command-line writers.
    import first, rounds, menus, teach
    calc = first.experiment()
    for source in (rounds,menus,teach):
        print('Rerunning original generator:',source.__name__,flush=True)
        calc.update(source.experiment(calc))
    require(calc.keys()==data.keys(),'original table names')
    for key,rows in calc.items():
        require(rows==data[key],'original row sequence '+key)
    print('Original generation matched all ten tables in row order.',flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--both',action='store_true',help='also rerun the original generators')
    args = parser.parse_args()
    data = read_tables()
    claims(data)
    import audit_rules, audit_menus, audit_construction, audit_physical, witness
    witness.examples(data,False)
    audit_rules.verify(data)
    audit_construction.verify(data)
    audit_menus.verify(data)
    audit_physical.verify(data)
    if args.both:
        original(data)
    print('OK',flush=True)


if __name__=='__main__':
    main()
