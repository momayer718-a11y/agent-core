"""Offline replay and independent checks. All data are read directly from here."""
import hashlib
import json
from pathlib import Path
from collections import Counter
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
DIGESTS = {
    'DUAL.md': '6982f14a050805f5693f1470e3b8abafffe21e7b70f1e8764aa99e91c2138bce',
    'LONGER.md': 'fa4dbfe7c1dd3c7604cf3a017a903fda45018c93e335fc1adb0c61659e0286c5',
    'OUTCOME.md': '18450680857db82031f08f0285a96e949f66a9ef2c9f13a575ecc4a82bc9cadb',
    'PIVOT.md': '20eb16e773c69262a887c7face6e6b13a9893c6fa33989a01e75aba0c74681e5',
    'PLAN.md': '5c2cdd653b585f43808ddc2d8c608c6a10e0ce28ab3fa528f633ff97139cce65',
    'PROOF.md': '910b7b58596c4ba3c8bcf701a8f55f2dc064c2f1ad01d3d6a39de6d5f0717c13',
    'REPORT.md': '00c6349156e72d3ba67ed8d364b97fa52ce4a2965fd96b71b60c3dd660666067',
    'SHUTTER.md': 'afc1fc60431aa7df81aea9c5d1011e31b8042328b878779534f84fcfe16aa79b',
    'check_events.py': 'c538035572ea059b5a4ea499b477e836f22c4f2ccfaaccba86d9669f6dffafcf',
    'check_idle.py': 'dc6ee30d9b8d73d25c31ae07ea4baeb40a6ef6ef01cbf270d8fd93bef81a4efb',
    'check_shutter.py': 'dd3740b8876640e0f3f56ced1f6642f03872523666530967dda000e72726f8b4',
    'demo.py': 'cabf191e4a1dad9edae5bc0c3e0eafd60badfe5937e624bb42bff3a87693ccfa',
    'events.py': 'b8bc773ca3b1155b2c9c0c9343b14f6d22c0ccb6367a2b2ce1c22295a90ba755',
    'events_a.jsonl': '60f69407c7bd54b95ab8f755e051a374d4b3666fa8e82a206d7ebfce6bb01128',
    'events_b.jsonl': '17abe98524d3969e9f1ca4932e543ebbd53aaba5e3545f29a91c1bc13b81f591',
    'events_c.jsonl': 'f13be83e03ce6326036c07006f8e28b8955ac008f19a076d26e6bc88e593500d',
    'idle.py': 'b8c1539646ecb03477b4dc0becda5e532083d6a48fec8f14ec147f3649c3db56',
    'idle_a.jsonl': 'fda10289aeb30ba8f317eff822646a67441363e40d593115501743ee68919bf5',
    'idle_b.jsonl': '8e21f831d69b0b901434f16321181333c1016f5ee491342953e7f1a23a1e1045',
    'idle_c.jsonl': 'eb28487e473d98288db407fbbb03463e23fcada7ba71fb5a48aa99ccf2dc0ceb',
    'independent.py': '126f2fe452d668bb95a8e293ab52c47a0689cc74867a3a33cef8f62f9ae69601',
    'loop.jsonl': '1dba4591af4c5d23931ee640c5b3f6149f00f628d0657d2362200cc16c52051c',
    'loop.py': 'adec9343481a2d712c208d26d6a6eddf09eb3b4ab6dad73116d633980b61cb99',
    'rocker.py': '883db5e9f11c73cf24468c95a0f981285df2e268ef9285e3d95b52920cecb871',
    'rocker_a.jsonl': 'd0581d316bca402fffaf72d6ede80b21b57dc65169a7f9348a57b7469471314c',
    'rocker_b.jsonl': 'c871e340d7e7683be9bf8b9fa83be3d534872155d70070a0b58163fd926a0582',
    'rocker_c.jsonl': '08280932f4959367508e7aefa6ba37168dd0f5fdb8d923d2a9998ae128a838a9',
    'shutter.jsonl': '9475d1626528e0c5d7acb766d4e495f80e8724d2aa562d3b6f2e5e91af4b1cbd',
    'shutter.py': '6e8cf6de6f61624584d833cb25de43b3c8c75151b346b960bc5637f010f1d3e4',
    'support.svg': '56ff8bf4db8c164ab68bb3b005749d0dd89de52649d4991f6f167681ba708b98',
}


def replay(generate, files):
    it = generate()
    for name in files.split():
        with (ROOT/(name+'.jsonl')).open('rb') as f:
            for expected in f:
                candidate = json.dumps(next(it),separators=(',',':'))+'\n'
                if candidate.encode() != expected:
                    raise ValueError('replay mismatch in '+name)
        print('replayed', name, flush=True)
    if next(it,None) is not None:
        raise ValueError('unexpected record in '+files)


def summaries():
    from independent import require, read, classify
    second, third, fourth, fifth = Counter(), Counter(), Counter(), Counter()
    for v in read('events_a','events_b','events_c'):
        n = v['n']
        for k,d,codes in v['groups']:
            for i in codes:
                a = v['catalog'][i]
                name = 'off' if a[2]==0 else 'up' if a[3]==a[5] else (
                    'slow' if a[2]*n<a[3]*k else 'full')
                second[name]+=1
    require(second==Counter(off=40242,up=360721,slow=59410,full=142169),second)
    for v in read('rocker_a','rocker_b','rocker_c'):
        letters = [classify(a) for a in v['catalog']]
        for k,d,h,series in v['groups']:
            for r,ids in enumerate(series):
                for i in (0,2):
                    third[i,letters[ids[i]]+letters[ids[i+1]]]+=1
    for key, counts in {'AA':(45574,45855),'BB':(8327,8521),'AB':(115,110),
                        'BA':(0,0),'--':(2967,2967)}.items():
        require((third[0,key],third[2,key])==counts,key)
    for v in read('idle_a','idle_b','idle_c'):
        for key,t in v['counts'].items():
            fourth[key[:2]] += t
    for key,value in dict(AA=452067,BB=55438,AB=326,BA=326,MM=268676).items():
        require(fourth[key] == value, key)
    for n,k,d,h,r,T,w,cases in read('shutter'):
        for z in cases:
            if w[:2]=='AB' and len(z)>2:
                fifth['eligible']+=1
                fifth['flipped']+=z[0][-1]!=z[1][-1] and z[1][-1].isupper()
    require(fifth == Counter(eligible=613,flipped=326),fifth)


def main():
    for name,digest in DIGESTS.items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('mismatch in '+name)
    print('files checked', len(DIGESTS), flush=True)

    import loop, events, rocker, idle, shutter
    from independent import check_first, check_third
    from check_events import check_second
    from check_idle import check_fourth
    from check_shutter import check_fifth
    from demo import diagram
    replay(loop.survey, 'loop')
    check_first()
    replay(events.survey, 'events_a events_b events_c')
    check_second()
    replay(rocker.survey, 'rocker_a rocker_b rocker_c')
    check_third()
    replay(idle.survey, 'idle_a idle_b idle_c')
    check_fourth()
    replay(shutter.survey, 'shutter')
    check_fifth()
    summaries()
    if diagram().encode() != (ROOT/'support.svg').read_bytes():
        raise ValueError('diagram')
    print('OK')


if __name__ == '__main__':
    main()
