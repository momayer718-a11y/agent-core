"""Trace one pulse at a time. State strings list switches from left to right."""
from typing import NamedTuple


class Trace(NamedTuple):
    end: str | None
    steps: list
    loop: int | None

    def choices(self):
        return ''.join(str(take) for u,before,_,take,_ in self.steps if u>=len(before))


def trace(state, entry, links, taps, cached=False):
    """At a fork, show both the physical bit and the branch actually taken."""
    n = len(state)
    drain = n+len(taps)
    u = entry
    stored = (None,)*len(taps)
    visited = {}
    steps = []
    while u!=drain:
        key = u,state,stored
        if key in visited:
            return Trace(None,steps,visited[key])
        visited[key] = len(steps)
        before = state
        if u<n:
            value = take = int(state[u])
            state = state[:u]+str(1-value)+state[u+1:]
        else:
            r = u-n
            value = take = int(state[taps[r]])
            if cached:
                if stored[r] is None:
                    stored = stored[:r]+(value,)+stored[r+1:]
                take = stored[r]
        target = links[2*u+take]
        steps.append((u,before,value,take,target))
        u = target
    return Trace(state,steps,None)


def show(code, tap, word, initial=None):
    n = len(code)//2-1
    links = tuple(map(int,code))
    if initial is None:
        initial = '0'*n
    if not (2<=n<=8 and 2*n+2==len(code) and max(links)<=n+1 and 0<=tap<n
            and len(initial)==n and word and set(initial+word)<={'0','1'}):
        raise ValueError('Check wiring, tap, word and initial state')
    def node(u):
        return f'T{u}' if u<n else ('R' if u==n else 'D')
    print(f'\n接线 {code}   R 读取 T{tap}   起点 {initial}   输入 {word}')
    for cached in (False,True):
        state = initial
        print('每脉冲复用首读' if cached else '每次现读')
        for i,letter in enumerate(word,1):
            pulse = trace(state,int(letter),links,(tap,),cached)
            print(f'  第 {i} 笔   输入 {letter}')
            for j,(u,before,value,take,target) in enumerate(pulse.steps):
                note = f'   当前值 {value}   选线 {take}' if u==n else ''
                print(f'    {j:2}   {before}   {node(u)} → {node(target)}{note}')
            if pulse.loop is not None:
                print(f'    回到步 {pulse.loop} 的完整配置，周期 {len(pulse.steps)-pulse.loop}')
                break
            state = pulse.end
            print(f'    终态 {state}   奇偶 {state.count("1")%2}')


if __name__=='__main__':
    import sys
    args = sys.argv[1:]
    if not args:
        show('23324401',2,'00')
        show('03021424',2,'00')
        show('03021424',2,'11')
        show('1204415223',2,'1')
    elif len(args) in (3,4):
        show(args[0],int(args[1]),*args[2:])
    else:
        raise SystemExit('python3.14 -B witness.py LINKS TAP WORD [INITIAL]')
