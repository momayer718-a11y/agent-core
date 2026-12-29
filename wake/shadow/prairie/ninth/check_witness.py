"""Engineering tests of the constructive player, separate from the theorem."""
from itertools import product
from witness import TABLES, sweep, obstruction
from audit_local import update, require


def validate(all_seven=False):
    total = 0
    for name in TABLES:
        for n in (5,7,9,11,13,15,17):
            if n==5 or (n==7 and all_seven):
                inputs = ('0'+''.join(w) for w in product('0123',repeat=n-1))
            else:
                inputs = ['0'*n, '02'*(n//2)+'0', ('0213301'*n)[:n],
                          ('0123'*n)[:n], ('0321'*n)[:n], ('01312230'*n)[:n],
                          ('000001'*n)[:n], ('3333000011112222'*n)[:n]]
            for word in inputs:
                plan, locked, lap = sweep(name,word)
                # Replay in actual colors, with a separate update routine.
                now = word
                for site in plan:
                    z = update(name, now, site)
                    require(z!=now, 'non-changing move')
                    now = z
                require(now==locked and set(lap)==set(range(n)), 'witness lap')
                total += 1
            start, seq = obstruction(name,n)
            now = start
            changed = []
            for i in seq:
                z = update(name,now,i)
                if z!=now:
                    changed.append(i)
                now = z
            steps = {(v-u)%n for u,v in zip(changed,changed[1:]+changed[:1])}
            require(now==start and set(range(n))==set(seq) and
                    steps not in ({1},{n-1}), 'fair loop')
    print('Witness checks:',total,'start schedules and',len(TABLES)*7,'fair loops.')


if __name__=='__main__':
    validate(all_seven=True)
