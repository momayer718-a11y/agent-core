"""Read-only audit with closed-form trajectories and column matching."""
from pathlib import Path
from hashlib import sha256
import cells

ROOT = Path(__file__).resolve().parent
DIGEST = '93aac19edb5fd4cec9686d7810af38242934b38e4c4b5788d78edccef4eb04fb'
MODES = ('steady', 'reverse', 'tape')
I = range(6)


def audit():
    assert sha256((ROOT/'PLAN.md').read_bytes()).hexdigest() == DIGEST
    seeds = [(tuple((n >> j) & 1 for j in I), d)
             for n in range(64) for d in (1, -1)]
    assert sorted(seeds) == sorted(cells.cases())
    lines = []
    seen = 0
    for mode in MODES:
        counts = [[0]*5 for _ in range(13)]
        groups = {key: [0]*4 for key in ('single', 'symmetric', 'other')}
        first = 0
        for x, d in seeds:
            key = ('single' if x.count(1) == 1 else 'symmetric'
                   if x == x[2:]+x[:2] else 'other')
            assert cells.group(x) == key
            def offset(t):
                return d*(12-t if mode == 'reverse' and t > 6 else t)
            frames = [tuple(x[(j-offset(t))%6] for j in I) for t in range(14)]
            trace = list(cells.run(x, d, mode))
            mirror = list(cells.run(x[::-1], -d, mode))
            steady = list(cells.run(x, d, 'steady'))
            assert len(trace) == 13
            all_ok, ports = [], []
            for t, (state, reports, edges, nxt) in enumerate(trace):
                assert state == frames[t] and nxt == frames[t+1]
                assert len(reports) == 6
                if mode != 'reverse' or t <= 6:
                    assert (state, reports) == steady[t][:2]
                step = offset(t+1)-offset(t)
                real = mode != 'tape'
                assert edges == ({(j, (j+step)%6) for j in I} if real else set())
                m, mr, me, mn = mirror[t]
                assert m == state[::-1] and mn == nxt[::-1]
                assert me == {(5-a,5-b) for a,b in edges}
                past = frames[max(0,t-6):t+1]
                columns = list(zip(*past))
                perfect = True
                ports.append(tuple(r[:2] for r in reports))
                for j in I:
                    seen += 1
                    left, own, right = (columns[k%6] for k in (j-1,j,j+1))
                    a = int(right[:-1] == own[1:])-int(left[:-1] == own[1:])
                    b = int(right[1:] == own[:-1])-int(left[1:] == own[:-1])
                    pred = (state[(j+a)%6], state[j]) if a*b else None
                    assert reports[j] == (a,b,pred)
                    assert mr[5-j] == (-a,-b,pred)
                    correct = real and (a,b) == (-step,step)
                    perfect &= correct
                    flags = (real and a == -step, real and b == step,
                             bool(a*b), correct, pred == (nxt[j],nxt[(j+b)%6]))
                    counts[t] = [v+flag for v,flag in zip(counts[t],flags)]
                all_ok.append(perfect)
            stable = all(all_ok[6:]) and len(set(ports[6:])) == 1
            first += key == 'single' and all_ok[1]
            for k, flag in enumerate((True, all_ok[6], all_ok[12], stable)):
                groups[key][k] += flag
            if x == (1,0,0,0,0,0) and d == 1:
                assert trace[1][1][0] == (0,1,None)
                assert trace[2][1][0] == (-1,1,(0,0))
                assert trace[6][1][0] == (-1,1,(0,1))
                assert trace[6][3][:2] == (0,int(mode != 'reverse'))
                if mode == 'reverse':
                    assert trace[12][1][0] == (1,-1,(0,1))
                lines.append(f'{mode} 零格第6拍出边 ' +
                             str(sorted(b for a,b in trace[6][2] if a == 0)))
        assert cells.count(mode) == (counts, groups, first)
        assert [v[0] for v in groups.values()] == [12,8,108]
        assert first == 0 and groups['symmetric'][1:] == [0]*3
        assert (groups['single'][3] >= 10) == (mode == 'steady')
        assert sum(v[3] for v in groups.values()) == 120*(mode == 'steady')
        lines.append(f'{mode} 单件首拍 {first}/12')
        for key, row in groups.items():
            lines.append(key+' '+' '.join(map(str,row)))
        for t, row in enumerate(counts):
            lines.append(f'{t:2} '+' '.join(map(str,row)))
    assert seen == 29952 and seen*2 == 59904 and seen//78 == 384
    lines.append('世界 384 格次 29952 单项 59904 翻转 29952')
    return '\n'.join(lines)


if __name__ == '__main__':
    data = audit()
    assert '\n'+data+'\n' in (ROOT/'REPORT.md').read_text(encoding='utf8')
    print('OK', DIGEST, data.splitlines()[-1])
