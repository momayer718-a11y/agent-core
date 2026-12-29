"""Read-only reconstruction, internal accounting, and a separate calendar."""
import os
import sys
from pathlib import Path
from zlib import crc32

sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit('Assertions must be enabled.')


def inventory():
    files = set()
    for line in Path('CONTENTS.txt').read_text(encoding='ascii').splitlines():
        check, size, name = line.split()
        path = Path(name)
        assert path.name==name and path.is_file() and not path.is_symlink()
        data = path.read_bytes()
        assert name not in files and len(data)==int(size) and crc32(data)==int(check,16), name
        files.add(name)
    assert len(files)==41
    return files


def accounting():
    from calendar_check import rows
    fixed = {(z['n'],z['m']):z for key in ('first','longer') for z in rows(key)}
    steady = {(z['n'],z['m']):z for z in rows('season')}
    assert fixed.keys()==steady.keys()=={(n,m) for n in (4,5,6) for m in (2,3,4)}
    summary = {}
    for m in (2,3,4):
        lines = [z for z in rows('long_times' if m==4 else 'times') if z['m']==m]
        for n in (4,5,6):
            main = fixed[n,m]
            assert main['total']==(n*(n-1)//2-1)**(2*m)
            assert main['total']==sum(main[k] for k in ('unbroken','unrecovered','fresh_enough','strict'))
            group = [z for z in lines if z['n']==n]
            assert main['strict']==sum(z['cases'] for z in group if z['gate']==1)
            assert not any(z['gate']==4 for z in group)
        for gate in (1,2,3):
            summary[m,gate] = [sum(z['cases'] for z in lines if z['gate']==gate and
                                  (z['experienced']>z['control'])-(z['experienced']<z['control'])==s)
                               for s in (-1,0,1)]
    assert [a+b for a,b in zip(summary[2,3],summary[3,3])]==[0,130168,0]
    assert summary[4,3]==[0,52752932,75024]
    remove = list(rows('remove'))
    for f in rows('fade'):
        n,m,k = idx = f['n'],f['m'],f['k']
        a = fixed[n,m]
        assert f['total']==a['total']
        if k==16:
            assert all(f[t]==a[t] for t in ('unbroken','unrecovered','fresh_enough'))
            assert f['matched']+f['different_trips']+f['different_access']==a['strict']
        assert f['matched']==sum(z['cases'] for z in remove if (z['n'],z['m'],z['k'])==idx)
        assert f['protected']==0 and f['worse']==f['lost']
    expected = {4:(558080,558080),5:(289784832,270517248),6:(4818733056,4741662720)}
    for n,amounts in expected.items():
        cuts = [r for r in rows('season_shifts') if r['n']==n]
        assert all(max(r['experienced'],r['control'])<=r['reset'] for r in cuts)
        assert all(r['experienced']==r['control'] or
                   max(r['experienced'],r['control'])==r['reset'] for r in cuts)
        early = [r for r in cuts if r['experienced']<r['reset']]
        both = [r for r in early if r['experienced']==r['control']]
        assert tuple(sum(r['words']*(r['high']-r['low']) for r in a)
                     for a in (early,both))==amounts
    for t in rows('transfer'):
        n,m = key = t['n'],t['m']
        z = steady[key]
        q = t['unit']
        assert t['pairs']==z['words']==fixed[key]['total']
        assert q==z['unit']==1 << (5*(m+1))
        assert z['strict']==t['strict']==sum(z[k] for k in ('better','equal','worse'))
        assert z['strict']==sum(row['mass'] for row in rows('season_times')
                                 if (row['n'],row['m'])==key)
        assert not (t['sign_switch_history'] or t['order_violation'] or t['lost'] or t['protected'])
        group = [row for row in rows('transfer_times') if (row['n'],row['m'])==key]
        hist = [row for row in rows('transfer_histories') if (row['n'],row['m'])==key]
        assert not any(row['order']=='crossed' for row in hist)
        assert sum(row['mass'] for row in hist)+t['no_new']==t['strict']
        assert sum(row['mass'] for row in group)==t['eligible']<=t['triples']*q
        assert not any(row['loss_cases'] for row in group if row['experienced']<row['control'])
        assert t['better_twice']==sum(row['mass'] for row in group if row['replay']=='better'
                                      and row['experienced']<row['control'])
        assert t['better_but_paid_without_loss']==sum(row['paid_more_without_loss']
                   for row in group if row['experienced']<row['control'])
        assert t['late_both']==sum(row['mass'] for row in group
                                   if row['experienced']==row['control']==m+1)
        if z['better']:
            assert z['better']==sum(row['mass'] for row in hist if row['replay']=='better'
                                     and row['available']=='better_equal')
        for kind in ('better','worse'):
            tally = sum((row['high']-row['low'])*row['words'] for row in rows('season_shifts')
                        if (row['n'],row['m'])==key and
                        (row['experienced']<row['control'] if kind=='better'
                         else row['experienced']>row['control']))
            assert tally==z[kind]


def main():
    os.chdir(Path(__file__).resolve().parent)
    files = inventory()
    from tracks import census
    from wide import extended
    from fading import fade_tables
    from season import season_tables
    from transfer import transfer_tables
    from calendar_check import witnesses, rows, small_counts
    from exhibits import exhibits
    from fixed_check import check
    from fade_check import check_fading
    from ruler import audit
    accounting()
    assert witnesses()==418
    print('Inventory, denominators and 418 calendar checks passed.',flush=True)
    produced = set()

    def compare(generated):
        for name,content in generated.items():
            assert name in files and name not in produced
            assert Path(name).read_bytes()==content.encode('utf8'), name
            produced.add(name)
        print('Rebuilt',', '.join(generated),flush=True)

    compare(exhibits())
    compare(census())
    compare(extended())
    compare(fade_tables())
    compare(season_tables())
    change,directions = transfer_tables()
    compare(change)
    for row in rows('season'):
        assert all(directions[row['n'],row['m']][k]==row[k] for k in ('better','equal','worse'))
    assert produced=={n for n in files if n.endswith(('.csv','.svg'))}
    assert len(produced)==22
    assert small_counts()==1210793
    print('Full scalar calendars without relabelling passed.',flush=True)
    for n in (4,5,6):
        for m in (2,3,4):
            check(n,m)
            if m<4:
                check_fading(n,m)
    print('Second counts for fixed lifetimes and all 84 fading cells passed.',flush=True)
    for n in (4,5,6):
        for m in (2,3,4):
            print('Auditing signed interval lengths',n,m,flush=True)
            audit(n,m)
    assert files==inventory()
    print('PASS | 20 tables, 2 figures, 5 studies | read only')


if __name__=='__main__':
    main()
