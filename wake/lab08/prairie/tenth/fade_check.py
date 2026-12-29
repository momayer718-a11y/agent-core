"""Second census for all 84 half-life cells using complete, scalar balances."""
from collections import Counter
from itertools import product

from calendar_check import Diary, orders, rows
from ruler import prefixes


def check_fading(n,m):
    ledger = Counter()
    cuts = Counter()
    pay = Counter()
    calls = 0
    fields = ('experienced','control','drop_old_e','drop_old_c','drop_return_both')
    for p,mult in prefixes(n,m):
        for f in product(orders(n),repeat=m):
            k = 16
            while k>=3:
                cal = Diary(n,m+1,k,16)
                tag,rec = cal.replay(p,f)
                calls += 1
                for h in range(max(3,cal.floor+1),k+1):
                    ledger[h,tag] += mult
                    if tag!='matched':
                        continue
                    label = ('better' if rec['experienced']<rec['control'] else
                             'worse' if rec['experienced']>rec['control'] else 'equal')
                    cuts[h,*(rec[key] for key in fields)] += mult
                    ledger[h,label] += mult
                    ledger[h,'protected'] += mult*(rec['experienced']==0<rec['control'])
                    ledger[h,'lost'] += mult*(rec['control']==0<rec['experienced'])
                    for key,v in rec.items():
                        if key.endswith(('_days','_more','_less')):
                            pay[h,label,key] += mult*v
                    pay[h,label,'loss_cases'] += mult*(rec['loss_days']>0)
                    pay[h,label,'gain_cases'] += mult*(rec['gain_days']>0)
                k = cal.floor
    for z in rows('fade'):
        if (z['n'],z['m'])==(n,m):
            for key,v in z.items():
                if key not in ('n','m','k','total'):
                    assert ledger[z['k'],key]==v, (z,key,ledger[z['k'],key])
    expected = {(z['k'],*(z[key] for key in fields)):z['cases'] for z in rows('remove')
                if (z['n'],z['m'])==(n,m)}
    assert cuts==expected
    for z in rows('bills'):
        if (z['n'],z['m'])==(n,m):
            for key,v in z.items():
                if key not in ('n','m','k','effect','cases'):
                    assert pay[z['k'],z['effect'],key]==v
    return calls


if __name__=='__main__':
    for n in (4,5,6):
        for m in (2,3):
            print(n,m,check_fading(n,m),flush=True)
