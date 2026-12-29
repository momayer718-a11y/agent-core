"""Read-only, self-contained validation. --full also repeats direct simulation."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
FILES = {
    'DELAY.md': '63b0e5850a9651d3e738868dd18e758a7e981f01c92c68dbe2de5eaacd673d86',
    'FOLD.md': 'af8d8f8745d13ef35158d6f00d71c2dea34d4225928ff052c882808b8a623164',
    'LIMIT.md': '2f7c514005efab32eb9b1762a108176ba6064d966f1bac0a25a9bf7c71cde4e0',
    'PIVOT.md': '65da218dde77ee7c2eb96a4897378af08d7eb17af06d8ace07617624a15acf87',
    'PLAN.md': '6de96980893ec1dde7b8269d41f4470ca202989597574ffb64d4c61c203465bb',
    'REPORT.md': 'bc67ab232eabe9030b5207067832439095182c67d83b6676f47be214e6437d0a',
    'RESULT.md': 'ee399f59813bc26ae306be4401192dab0811caac00839a6aa75372b699499249',
    'backlog.jsonl': '7f13d19dbfc7efa71398533d3e8fc1112f156d3a4789b0a2d59d31089aa2befb',
    'backlog.py': '70f57fdf548b0b71237d548848abd4ae6b6c18998107664c4d39f141ac85fc93',
    'check_early.py': '76fc2609cee842bc73f73bb45a644f8691ab8643403e93e36d56750c6a5ca8bb',
    'check_late.py': '2b45a849cd8cf984e8fc226fa869fe73413842bece297e05918bc379ce13feb4',
    'demo.py': '3d1f959f4a2d665791c52437242624358044946d3ebeb192bc77e56c44cce14e',
    'figure.py': '54f0087857336471cf110762118e51c79a64579af9cf408210ae37649687b295',
    'fold.jsonl': 'a696cd92fba824c6ced57b7a10582508ec667f27cd440ba45e9fe0f49df9db95',
    'fold.py': 'f7b07b8f36f203b461a3a56d8642725ded0c4ba4325f93789bd3480f48454533',
    'receipt.jsonl': 'e8874a2fb6b47a3b82fac8bfdcd8c26c7283846de415306d9837f90a585ecb91',
    'receipt.py': 'd6ce407fe7908609dc6ffddf1e7e5cf3f6be3aadaee1dd5b7ac19da2cc12a440',
    'ring.jsonl': 'c65950535ba8304f4926d0950871e45bb005f1f25c1a65ad9bedaf33f0d3e2e5',
    'ring.py': '68c431cdb09bfa52e4e475b5ba941d4a8b21cf3cb0ede3bd413ca43abd4f349a',
    'route.svg': '1ad937d45f2fc501df0cc188f53eb824a151fa6f2c4a5c1dbeecf35357a99843',
    'shop.jsonl': '8ead92e141e0bf307debc4285213edd574db3ddd58b855f1c1d7e08ae2c55b57',
    'shop.py': '4a4cfd1f04bb46bef5fa6c2b0bd087cdf0454cc6e38c03d031bd9dc0d1fc906e',
    'spacing.jsonl': '0cf105a3ef44bf0535d699bf5489dd7247f17a7cabc85d4514ccc331a5f073e0',
    'spacing.py': '415acb6589c6ab2108dc0873fe29cf17c9a26ad9a94d5188b449cbd129d3a525',
}


def validate_files():
    for name,digest in FILES.items():
        p = ROOT/name
        if p.is_symlink() or not p.is_file() or sha256(p.read_bytes()).hexdigest()!=digest:
            raise ValueError('missing or changed: '+name)


def replay(source):
    name = source.__name__+'.jsonl'
    if Path(source.__file__).resolve().parent!=ROOT:
        raise ValueError('unexpected source')
    total = 0
    with (ROOT/name).open('rb') as handle:
        for total,(stored,new) in enumerate(zip(handle,source.survey(),strict=True),1):
            actual = (json.dumps(new,separators=(',',':'))+'\n').encode('utf-8')
            if stored!=actual:
                raise ValueError(name+' differs at row '+str(total))
    print(name,total,'rows reproduced',flush=True)


def same(label,actual,want):
    if actual!=want:
        raise ValueError(label+' totals differ: '+repr(actual))
    print(label,'checked',flush=True)


def main():
    if sys.argv[1:] not in ([],['--full']):
        raise SystemExit('usage: verify.py [--full]')
    validate_files()
    import check_early as a
    import check_late as b
    import figure,demo,shop
    if len(sys.argv)>1:
        import ring,spacing,receipt,backlog,fold
        for mod in (ring,spacing,receipt,backlog,fold,shop):
            replay(mod)
    same('1   2108 crowded rings',a.first_check(),
         [[2077,1072,7,24220,45756]]*2+[[2001,0,0,2108,45756]]*2+[[1825,0,0,2108,45756]])
    same('2   12338 spaced rings and restoration',a.second_check(),
         dict(cases=12338,hold=9765,queue=5642,correct=3605858))
    same('3   88569 hidden transit conditions',a.receipts(),
         dict(conditions=88569,unique=117,forced=202659,outlets=841446,
              complete=336,false=324,none_right=17))
    same('4   13413 long crossings',b.long_check(),
         (13413,9136,21021,[34434,34434,31257,31257,23297]))
    same('5   5970 layouts and 124782 local conditions',b.fold_check(),
         (5970,124782,[0]*5+[1276]*2+[1173]*3,
          [41594]*2+[41596]*3+[98033]*2+[96341]*3))
    same('    36 routing traces',b.shop_check(),36)
    same('    event positions',demo.disturbances(),[[3*i,33-3*i] for i in range(6)])
    witness = shop.run(True,3,'work')
    restored = shop.run(True,3,'reset')
    same('    restoration',restored['changes'],witness['changes'])
    same('    remaining guides',
         [sum(d.bit_count() for d in demo.snapshot(restored,t)) for t in (0,27,36,45)],
         [36,16,11,6])
    same('    later deliveries',restored['scores'][1:],[[48,120,0],[144,0,0]])
    same('    illustration',figure.draw().encode('utf-8')==(ROOT/'route.svg').read_bytes(),True)
    validate_files()
    print('OK')


if __name__=='__main__':
    main()
