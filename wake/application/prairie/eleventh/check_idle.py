"""Independent fourth check, using tray sets and a circular departure schedule."""
from collections import Counter
from independent import read, require, initial, assess, summarize, classify


def spine(n,k,d,T,board):
    places = initial(n,k,board)[0]
    seen, states, steps = {}, [], []
    t = 1
    while t < T or places not in seen:
        if t >= T:
            seen[places] = t
        states.append(places)
        shift = [i for i in places if i != n and (i+1)%n not in places and (i or t >= T)]
        steps.append(shift)
        places = frozenset(1 if i == n else (i+1)%n if i in shift else i for i in places)
        t += 1
        require(t < 200_000, 'unsettled')
    begin = seen[places]
    section = steps[begin-1:]
    p = len(section)
    exits, loads, pulses = [[i for i, step in enumerate(section) if edge in step]
                            for edge in (0, n-1, d-1)]
    lags = [min((a-b-1)%p+1 for b in loads) for a in pulses]
    code = [begin, p, sum(2**j for j in places),
            [i for i in range(1, T) if 1 in steps[i-1]],
            [i for i in range(1, begin) if 0 in steps[i-1]], exits, loads, pulses, lags]
    return code, states[begin-1:]


def positions(n,k,T,board):
    # Relative to the second tray, or to the first fixed launch without a prop.
    b = min(n-2*(k-1), T-int(board == 2)) if board else n-2*(k-1)
    return list(range(0, 2*(k-1), 2))+[n-b]


def pattern(n, d, pos):
    ages = [min((a+d-b-1)%n+1 for b in pos) for a in pos]
    gap = max(b-a for a, b in zip(pos, pos[1:]+[n]))
    return [(('A' if max(ages) <= r else 'B' if min(ages) > r else 'M'), gap)
            for r in range(n+1)]


def charge_states(n, d, h, r, run, side):
    code, sites = run
    p = len(sites)
    progress = []
    spring = [0, 0]
    lever = 0
    for tick in range(-2*n, p):
        j = tick % p
        if tick >= 0:
            require(spring[side-1] and not spring[2-side], (code,j,spring))
            progress.append((sites[j], *spring, lever))
        target = int(not lever)
        spring = [max(0, old-1) for old in spring]
        if j in code[7]:
            spring[target] = h
        lever = r if j in code[6] else max(0, lever-1)
    return progress


def check_fourth():
    rows = read('idle_a','idle_b','idle_c')
    combined, outcomes, total = Counter(), Counter(), 0
    for n in range(8,21):
        row = next(rows)
        require(row['n'] == n, n)
        groups = iter(row['groups'])
        labels = Counter()
        tests = {(k,d,h,r,T): (word,v) for k,d,h,r,T,word,v in row['tests']}
        require(len(tests) == len(row['tests']), n)
        for k in range(2, n//2+1):
            for d in range(4,n-k+2):
                for T in range(3,d+1):
                    a,b,c,stored = next(groups)
                    require((a,b,c) == (k,d,T), (a,b,c))
                    simulations = [spine(n,k,d,T,i) for i in (1,2,0)]
                    require(stored == [x[0] for x in simulations], (n,k,d,T))
                    patterns = []
                    for board, (code, _) in zip((1,2,0), simulations):
                        pos = positions(n,k,T,board)
                        gap = max(b-a for a,b in zip(pos,pos[1:]+[n]))
                        p = code[1]
                        contact = code[7]
                        real = max(b-a for a,b in zip(contact,contact[1:]+[contact[0]+p]))
                        bounds = pattern(n,d,pos)
                        require(gap == real, (n,k,T,board))
                        for r, (letter, _) in enumerate(bounds):
                            marks = {int(t <= r) for t in code[8]}
                            require(letter == ('M' if len(marks)>1 else 'A' if 1 in marks else 'B'),
                                    (n,k,T,d,board,r))
                        patterns.append(bounds)
                    for r in range(n+1):
                        profiles = [z[r] for z in patterns]
                        for h in range(1,n+1):
                            word = ''.join(x if h >= g or x == 'M' else x.lower()
                                           for x,g in profiles)
                            labels[word] += 1
                            option = k == 2 and n == 2*d-r-1 and 1 <= r <= d-3 and h >= d
                            require((word[:2] == 'AB') == (option and T == d-r), (n,k,d,h,r,T))
                            require((word[:2] == 'BA') == (option and T == d), (n,k,d,h,r,T))
                            if word[:2] not in ('AB','BA'):
                                continue
                            saved, trials = tests.pop((k,d,h,r,T))
                            require(word == saved and len(trials)==2, saved)
                            combined[word] += 1
                            for j, trial in enumerate(trials):
                                side = 'AB'.index(word[j])+1
                                states = charge_states(n,d,h,r,simulations[j],side)
                                require(len(trial) == len(states), (n,h,r,T))
                                for s, results in zip(states,trial):
                                    status = []
                                    require(len(results) == 3, results)
                                    for i,(cut, rec) in enumerate(zip((0,side,3-side), results)):
                                        z = assess(n,d,h,s,r=r,remove=cut)
                                        first = next(([t,a[0]] for t,a in enumerate(z[1]) if a[0]), [-1,0])
                                        out = summarize(z)
                                        require(first + out == rec, (n,k,d,h,r,T,s))
                                        status.append(classify(out))
                                        require(first[1] == (0 if i == 1 else side), first)
                                    outcomes[word[:2],word[j],''.join(status)] += 1
        require(next(groups,None) is None and not tests, (n,len(tests)))
        require(labels == Counter(row['counts']), n)
        total += sum(labels.values())
    require(total == 1270262 and next(rows,None) is None, total)
    require(combined == Counter(ABB=186, ABb=140, BAB=186, BAb=140), combined)
    for order in ('AB', 'BA'):
        require(outcomes[order,'A','A-A']==4858, outcomes)
        for tag, count in [('B-B',3147),('b-b',777),('B-b',759),('M-b',546)]:
            require(outcomes[order,'B',tag]==count, outcomes)
    require(sum(outcomes.values()) == 20174, outcomes)
    print('idle', total, dict(combined), 'outage phases', sum(outcomes.values()), flush=True)


if __name__ == '__main__':
    check_fourth()
