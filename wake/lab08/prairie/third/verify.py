"""Replay paired economies in memory. Python 3.14."""
from random import Random
from pathlib import Path
from statistics import mean

people = range(36)
food = [i//12 for i in people]
product = [(f+1)%3 for f in food]
arms = ('free','ban','all','full')


def receive(f, policy, item):
    if item == f:
        return (f+1)%3, 1
    if item == 3:
        return (3, 0) if policy & 2 else None
    if item == (f+2)%3 and policy & 1:
        return item, 0
    return None


table = [[[receive(f,p,x) for x in range(4)] for p in range(4)] for f in range(3)]


def simulate(seed, arm, audit=False):
    r = Random(seed)
    policy = [r.randrange(2)+2*r.randrange(2) for i in people]
    stock = [3 if arm!='full' and i%12<2 else product[i] for i in people]
    totals = [0]*5
    for season in range(60):
        rules = policy if arm=='free' else [(p&1)+2*(arm=='all') for p in policy]
        willing = sum(p>>1 for p in rules)
        score = [0]*36
        moves = paid = indirect = 0
        for _ in range(720):
            i = r.randrange(36)
            j = r.randrange(35)
            j += j>=i
            x,y = stock[i],stock[j]
            if x==y:
                continue
            if audit:
                def accepts(k,z):
                    if z==3:
                        return rules[k]>=2
                    return z==food[k] or (z!=product[k] and rules[k]%2)
                if not (accepts(i,y) and accepts(j,x)):
                    continue
                a,b = int(y==food[i]),int(x==food[j])
                stock[i],stock[j] = product[i] if a else y, product[j] if b else x
            else:
                left = table[food[i]][rules[i]][y]
                if left is None:
                    continue
                right = table[food[j]][rules[j]][x]
                if right is None:
                    continue
                stock[i],a = left
                stock[j],b = right
            if a!=(y==food[i]) or b!=(x==food[j]):
                raise ValueError('consumption')
            score[i]+=a
            score[j]+=b
            moves += x==3 or y==3
            paid += (x==3)*a + (y==3)*b
            indirect += (x!=3 and x!=product[i]) + (y!=3 and y!=product[j])
        if stock.count(3)!=(0 if arm=='full' else 6) or any(stock[k]==food[k] for k in people):
            raise ValueError('inventory')
        row = [sum(score),willing,moves,paid,indirect]
        if season>=30:
            totals = [x+y for x,y in zip(totals,row)]
        new = []
        for i in people:
            j = food[i]*12+r.randrange(12)
            p = policy[j if score[j]>score[i] else i]
            new.append(p ^ int(r.random()<.02) ^ (2*int(r.random()<.02)))
        policy = new
    return totals


def render(audit=False):
    lines = ['seed,arm,meals,willing_person_seasons,transfers,paid_meals,third_goods_passed']
    for start in (3000,4000):
        batch = []
        for seed in range(start,start+64):
            rows = [simulate(seed,arm,audit) for arm in arms]
            for arm,row in zip(arms,rows):
                lines.append(','.join(map(str,[seed,arm,*row])))
            batch.append(rows)
        print(start, sum(f[0]>b[0] and f[3]>=30 for f,b,_,_ in batch))
        for k,arm in enumerate(arms):
            print(arm,[round(mean(c),2) for c in zip(*(g[k] for g in batch))],
                  'free wins',sum(g[0][0]>g[k][0] for g in batch))
        print('min paid',min(g[0][3] for g in batch))
        print('worst', min((f[0]-b[0],start+i,f,b) for i,(f,b,_,_) in enumerate(batch)))
    return ('\n'.join(lines)+'\n').encode()


if __name__=='__main__':
    saved = Path(__file__).with_name('markets.csv').read_bytes()
    if render()!=saved or render(True)!=saved:
        raise ValueError('replay mismatch')
    print('OK 512')
