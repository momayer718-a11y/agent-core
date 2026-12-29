"""Standard library, no writes. Run with -B. Add --original to rerun the generators too."""
import hashlib
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent


def integrity():
    entries = (HERE/'SHA256.txt').read_text(encoding='utf-8').splitlines()
    names = set()
    for line in entries:
        expected,name = line.split('  ')
        assert re.fullmatch(r'[a-zA-Z0-9_]+\.(py|md|csv|svg)',name)
        assert name not in names
        names.add(name)
        p = HERE/name
        assert p.is_file() and not p.is_symlink() and p.stat().st_size<4000000
        assert hashlib.sha256(p.read_bytes()).hexdigest()==expected,name
    for name in names:
        if name.endswith('.md'):
            doc = (HERE/name).read_text(encoding='utf-8')
            for dest in re.findall(r'\]\(([^)]+)\)',doc):
                assert dest in names or dest=='SHA256.txt',(name,dest)
    tables = [HERE/name for name in names if name.endswith('.csv')]
    assert len(tables)==19 and sum(len(p.read_bytes().splitlines())-1 for p in tables)==122369
    print('Content manifest and links checked.',flush=True)


def original():
    import opening
    import brake
    import local
    for module in (opening,brake,local):
        for key,text in zip(module.FILES,module.collect(),strict=True):
            assert (HERE/(key+'.csv')).read_bytes()==text.encode('utf-8'),key
        print('Generator matches byte for byte:',module.__name__,flush=True)


def main():
    if not __debug__:
        raise RuntimeError('Python assertions are required')
    if sys.argv[1:] not in ([],['--original']):
        raise SystemExit('python3.14 -B verify.py [--original]')
    integrity()
    import audit
    audit.audit()
    import draw
    for name,svg in draw.figures():
        assert (HERE/name).read_bytes()==svg.encode('utf-8'),name
    if '--original' in sys.argv:
        original()
    print('PASS: 19 tables, 122,369 records, two static figures.')


if __name__=='__main__':
    main()
