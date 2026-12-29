"""Read-only local verification. Add --full to also regenerate every data file."""
import os
from pathlib import Path
import re
import sys
from zlib import crc32

sys.dont_write_bytecode = True


def contents():
    catalog = Path('CONTENTS.txt')
    items = {}
    for line in catalog.read_text(encoding='ascii').splitlines():
        check,size,name = line.split()
        path = Path(name)
        assert re.fullmatch(r'[A-Za-z0-9_]+[.](csv|svg|md|py)',name) and name not in items
        assert path.is_file() and not path.is_symlink(),name
        value = path.read_bytes()
        assert len(value)==int(size) and f'{crc32(value):08x}'==check,name
        items[name] = value
    listing = {p.name for p in Path('.').iterdir() if p.suffix in ('.csv','.svg','.md','.py')}
    assert items.keys()==listing and len(items)==51
    for name,body in items.items():
        if name.endswith('.md'):
            for link in re.findall(r'\]\(([^)]+)\)',body.decode('utf8')):
                assert link in items or link==catalog.name,(name,link)
    return items


def accounting():
    from audit_tracks import table,numbers
    from fractions import Fraction
    for tag,expected in [('old',(2869344,1027968,326144,467584,34944,34944,0,0,140544)),
                         ('other',(5738688,792064,980096,512512,209664,163072,93184,332608,186368))]:
        rows = [r for r in table('first') if r['claim']==tag and r['h']=='6']
        fields = ('worlds live_only silent_only not_immediate remote_works direct_fails strict '
                  'opens_on_reset closes_on_reset')
        assert tuple(map(sum,zip(*(numbers(r,fields) for r in rows))))==expected
    assert sum(int(r['worlds']) for r in table('records'))==3965760
    panel = [r for r in table('spring') if r['rest']=='all' and int(r['full'])]
    assert [(r['claim'],*numbers(r,'L g h worlds full next_any')) for r in panel]==[
        ('old',4,2,6,35831808,1152,0),('other',4,2,6,71663616,2688,0)]
    for tag,expected,forget in [('old',(22118400,4328576,5760,0),(5760,4672,5056,5248,192)),
                                ('other',(44236800,8657152,9504,0),(9504,7584,8288,8672,832))]:
        rows = [numbers(r,'worlds apart_and_wash some every') for r in table('return') if r['claim']==tag]
        assert tuple(map(sum,zip(*rows)))==expected
        row = next(r for r in table('forget') if r['L']=='all' and r['claim']==tag)
        assert numbers(row,'cases same_cycle N_ever alt_ever alone')==forget
        assert Fraction(row['low12'])<Fraction(1,2) and Fraction(row['high12'])==Fraction(row['low12'])
        cut = [r for r in table('cut') if r['claim']==tag]
        assert min(int(r['replay_meets']) for r in cut)==1
        assert max(int(r['replay_meets']) for r in cut)==(11 if tag=='old' else 13)
        assert max(Fraction(*numbers(r,'hits period')) for r in cut)==Fraction(1,3)
    states = list(table('boards'))
    assert len(states)==1728 and sum(int(x['closure']) for x in states)==1124756
    assert sum(int(x['fixed'])>1 for x in states)==1680
    assert all(int(x['left'])==1 for x in states)
    words = list(table('erasure'))
    assert len(words)==116 and numbers(words[-1],'remaining excess')==(0,0)


def compare(items,files):
    for name,value in files.items():
        assert items[name]==value.encode('utf8'),name


def rebuild(items,done):
    import first,limits,springs,dates,eraser
    from yard import csv
    for label,fn in [('finite',first.run),('limits',limits.run),('springs',springs.run),
                     ('closed sets',eraser.run)]:
        group = fn()
        compare(items,group)
        done.update(group)
        print('Rebuilt',label,flush=True)
    # Reuse the fourth traversal that the fifth procedure performs.
    extra,rows = dates.run()
    heads = [
        ('return','L,g,claim,worlds,apart,apart_and_wash,some,every,mean'),
        ('cycles','L,g,skip,period,apart,wash,cases'),
        ('cut','L,g,claim,period,hits,replay_meets,cases'),
        ('rerouting','L,g,claim,every,period,gap,changed_return,changed_final,rounds'),
        ('return_examples','L,g,claim,every,kind,p,rest,guide,order,j,skip,period,hits,replay_meets')]
    for (name,head),data in zip(heads,rows,strict=True):
        extra[name+'.csv'] = csv(head,data)
    compare(items,extra)
    done.update(extra)
    assert done=={n for n in items if n.endswith(('.csv','.svg'))}
    print('All 24 data tables and 3 diagrams reproduced byte for byte.',flush=True)


def check():
    if not __debug__ or sys.argv[1:] not in ([],['--full']):
        raise SystemExit('Run without optimization. Optional argument is --full.')
    os.chdir(Path(__file__).resolve().parent)
    items = contents()
    accounting()
    import scenes,figures,audit_tracks,audit_idle,audit_loop
    exhibits = scenes.run()|figures.run()
    compare(items,exhibits)
    scenes.check()
    audit_tracks.check()
    audit_idle.check()
    audit_loop.check()
    if sys.argv[1:]:
        rebuild(items,set(exhibits))
    assert contents()==items
    print('PASS. Five studies checked. No writes required.',flush=True)


if __name__=='__main__':
    check()
