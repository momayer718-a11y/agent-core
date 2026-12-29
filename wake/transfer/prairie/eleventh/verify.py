"""Read-only, standard library. Run as python3.14 -B verify.py."""
from pathlib import Path
from hashlib import sha256
import re
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent


def integrity():
    lines = (HERE/'SHA256.txt').read_text(encoding='utf-8').splitlines()
    seen = set()
    for line in lines:
        value,filename = line.split('  ')
        assert re.fullmatch('[A-Za-z0-9_]+[.](py|md|csv|svg)',filename)
        assert filename not in seen
        seen.add(filename)
        p = HERE/filename
        assert p.is_file() and not p.is_symlink() and p.stat().st_size<4000000
        assert sha256(p.read_bytes()).hexdigest()==value, filename
    for name in seen:
        if name.endswith('.md'):
            body = (HERE/name).read_text(encoding='utf-8')
            for ref in re.findall(r'\]\(([^)]+)\)',body):
                assert ref in seen|{'SHA256.txt'}, (name,ref)
    print('Integrity and local links agree for',len(seen),'files plus SHA256.txt.',flush=True)


def same(filename,data):
    if (HERE/filename).read_bytes()!=data.encode('utf-8'):
        raise ValueError(filename+' does not reproduce')


def rebuild():
    import chain
    import actions
    import mix
    jobs = ((('counts','classes','states'),chain.census),
            (('actions','pair','schedules','failed','replay','labels'),actions.records),
            (mix.FILES,mix.records))
    total = 0
    for names,produce in jobs:
        for name,data in zip(names,produce(),strict=True):
            same(name+'.csv',data)
            total += data.count('\n')-1
        print('  reproduced',', '.join(names),flush=True)
    assert total==75405
    print('All',total,'data rows reproduced byte for byte.',flush=True)


def run():
    if not __debug__:
        raise RuntimeError('use Python with assertions enabled')
    integrity()
    rebuild()
    import audit
    audit.check()
    import draw
    for name,svg in draw.figures():
        same(name,svg)
    print('PASS: all three studies, independent checks and figures.')


if __name__=='__main__':
    run()
