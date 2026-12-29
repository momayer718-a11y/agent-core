"""Compact positive certificates for the one-use cases, plus intervention denominators."""
from collections import Counter
from bed import Bed,pack,unpack,read,tsv,live,service
from cohort import convert

SMALL = 'id ready send normal miss roads following after_pair'
MEASURES = ('basis n once transient cycle once_safe cycle_safe never_again locked_new '
            'locked_lost locked_kept locked_failed stable_lock stable_skip '
            'skip_lost skip_kept dx_old dx_recur')
SWAPS = ('basis filter eligible rows gains losses both neither stable_gains stable_losses')


def closure(b,h,old):
    seen = {h}
    points = [h]
    for s in points:
        d = b.day(s,True)
        send = b.choose(s)
        following = b.choose(d)
        assert live(s) and live(d)
        assert send in old and following in old
        x,y = b.day(s),b.day(d)
        yield (pack(s),send,pack(x),pack(d),service(d),following,pack(y))
        for z in (x,y):
            if z not in seen:
                seen.add(z)
                points.append(z)


def tables():
    records = {e['id']:e for e in read('opening.tsv')}
    after = {e['id']:e for e in read('closing.tsv')}
    place = list(read('placed.tsv'))
    cert = []
    for n,e in enumerate(read('lineage.tsv'),1):
        r = records.get(str(n))
        if not r or r['retired']=='0':
            continue
        b = Bed(*convert(e))
        h = unpack(after[str(n)]['orbit'])
        assert r['sW']=='1' and b.day(h)==h
        cert.extend((n,*v) for v in closure(b,h,r['old']))
    data,swaps = [],[]
    for label in ['id','initial']:
        selected = {}
        for n,r in records.items():
            selected.setdefault(r[label],n)
        ids = set(selected.values())
        tally = Counter()
        for k in ids:
            o,c = records[k],after[k]
            native = c['natural']=='1'
            lock = c['locked']=='1'
            alt = c['skipped']=='1'
            tally['n'] += 1
            tally[o['ordinary']] += 1
            if native:
                tally[o['ordinary']+'_safe'] += 1
            tally['never_again'] += int(o['retired'])
            tally['locked_'+('kept' if native and lock else 'lost' if native else
                             'new' if lock else 'failed')] += 1
            if native:
                tally['skip_kept' if alt else 'skip_lost'] += 1
            tally['stable_lock'] += int(c['stable_lock'])>0
            tally['stable_skip'] += int(c['stable_skip'])>0
            tally['dx_old' if int(o['retired']) else 'dx_recur'] += int(o['strict_wins'])
        data.append((label,*(tally[k] for k in MEASURES.split()[1:])))
        for f in ('wet','action','price'):
            rows = [r for r in place if r['id'] in ids and (f=='wet' or int(r[f]))]
            cc = Counter(r['change'] for r in rows)
            stable = Counter(r['change'] for r in rows if int(r['stable']))
            swaps.append((label,f,len({r['id'] for r in rows}),len(rows),cc['gains'],cc['losses'],
                          cc['tied_good'],cc['tied_bad'],stable['gains'],stable['losses']))
    return {'blocks.tsv':tsv(SMALL,cert),'retired.tsv':tsv(MEASURES,data),
            'swaps.tsv':tsv(SWAPS,swaps)}
