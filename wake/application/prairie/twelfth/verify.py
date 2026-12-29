"""Read-only verification in a stand-alone copy. Python 3.14, no dependencies."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
EXPECTED = {
    'ALWAYS.md': '6314303246a651f138bd6c05bb0dd3852d6cd7618cdfd489e731ccade62c82c1',
    'FINDINGS.md': 'abaa5161dff32d4bddc565e1f7101902f1ff481690f5bcc41eda5427a489a24a',
    'MILL.md': '8ab3daf32dfabbdf9f8a3da89c2484d705f2e2527eacc48372e680877bed3581',
    'PIVOT.md': 'a161b1f7513f555e07beef6dc51482736c71458961324ee6462b5bc4c80c06cc',
    'PLAN.md': 'cd4359c23b296e3c49dc3a063327659bf9cf4cf1fa0278ca9f5fe1101ed2dc1f',
    'REPORT.md': '4fb1adb825f72872799b67c58638dd7a67ee6d0bb237f09bf9fb507403ad3b14',
    'STRIP.md': '329829bddc490893527f578d46fa603c96e10f892a229f192f517a6d5b76154b',
    'always.jsonl': 'cda0752cca6c8eaa6c5e165b65dfff35d2203426906848392104bc73852153ed',
    'always.py': '6ada44efc3769dbd4f3efadca5c46477018919cd2dccefe7bf00288c54cdedb0',
    'audit.py': '08aa2521ee46efc12ab36f3f49de838af6eb7ecb21404b536f90088077ebdd31',
    'bare.jsonl': '50f9fbd9abab96d8e0f339925fcad1d50665a6b7c924e112c5719ec4b1664956',
    'bare.py': '6381d6ecd41f2240c828c911c3565c18282c2f25c934e44d726180728bcf8fa8',
    'check_sort.py': '454240976fbbfb86c3587235e356b836a729763f7372f10351b6abdcc9f9e007',
    'demo.py': '711d118e894b1850cb35709701da870e206b7c07bdb9d74c9dcfc9eac4faae04',
    'figure.py': '23fbcd174c221e9c357ba0188370a0ba29456f1a33f6d9b5dceb0a19989b6939',
    'mill.jsonl': 'f8c74dc7d281d7f9d775aec14bdf1542e11b1be8821eeb3cb92cfffb59009651',
    'mill.py': '39257346fa0a313e50793b2f12876a805d34b0b12f8bae04ff19429ea65d8234',
    'pin.jsonl': 'bdec8b6e223b62007054150dd1855c2ee8e0263c9138e8e0fc9e15d8c1bcc894',
    'pin.py': '16810f607a16efc438383cff81c80d15747d72ec626ab4011fd74bf261efa21f',
    'station.svg': '9042c344571138c429e895922a76edfac486e033ac36e75dba93e04436ccec62',
    'strip.jsonl': '85303c5cf5f916db199e9e4256f6ca645f56d7e3647c5108eccca23c81dd305f',
    'strip.py': '5885201b6efc8b9d6dc5d9789d934acef23dea07e4b357294236f8ab0779daad',
}


def check(test, message):
    if not test:
        raise ValueError(message)


def contents():
    for name,digest in EXPECTED.items():
        p = ROOT/name
        check(p.is_file() and not p.is_symlink() and sha256(p.read_bytes()).hexdigest()==digest,
              'missing or changed: '+name)


def regenerate(module):
    name = module.__name__+'.jsonl'
    rows = 0
    with (ROOT/name).open('rb') as file:
        for rows,(line,record) in enumerate(zip(file,module.survey(),strict=True),1):
            encoded = (json.dumps(record,separators=(',',':'))+'\n').encode('utf-8')
            check(line==encoded,name+' record '+str(rows))
    print(name,rows,'rows reproduced',flush=True)


def main():
    contents()
    import bare,pin,strip,mill,always
    import audit,check_sort,demo,figure
    for module in (bare,pin,strip,mill,always,audit,check_sort,demo,figure):
        check(Path(module.__file__).resolve().parent==ROOT,'unexpected module')
    for source in (bare,pin,strip,mill,always):
        regenerate(source)
    b = audit.bare_check()
    print('Corner and cycle checks',b,flush=True)
    sizes = [line for r in audit.rows('bare') if 'catalog' not in r for line in r['data']]
    check((sum(t>sum(s) for t,s in sizes),sum(len(s)==1 for _,s in sizes),
           max(t for t,_ in sizes))==(54781,145,5460),'period statistics')
    print('Return groups',audit.pin_check(),flush=True)
    print('Compiled transpositions',audit.strip_check(strip.command),flush=True)
    observed = check_sort.review()
    check(observed==dict(profiles=395,universal=257,ok=2104,partial=408,fail=1540,
                         original=248,lost=14,gained=5,all=20355,
                         kept_U=936,lost_U=188,gained_U=796,
                         joint_only=60,**{'pass':1732,'trap':15034,'break':3374},
                         exhaustive=171904,small_ok=27196),'sort counts')
    print('Track, timing and loading checks',observed,flush=True)
    one,two,trap = demo.witnesses()
    check((len(one),len(two),len(trap))==(17,31,9),'replay length')
    check((ROOT/'station.svg').read_bytes()==figure.draw().encode('utf-8'),'figure')
    print('Witnesses and diagram confirmed',flush=True)
    contents()
    print('OK')


if __name__=='__main__':
    main()
