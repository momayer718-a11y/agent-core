"""Read-only playback. Requests are physical input numbers, starting at zero."""
from argparse import ArgumentParser


def trace(state,requests,word='',phase=0,target='',special=0):
    n = len(state)//2
    alphabet = ''.join(map(str,range(n)))
    if not target:
        target = alphabet
    if not (2<=n<=10 and 2*n==len(state) and set(state+requests)<=set(alphabet)
            and ''.join(sorted(target))==alphabet and set(word)<={'0','1'}
            and 0<=phase<max(1,len(word)) and 0<=special<n):
        raise ValueError('Check the state, requests, target, input number and program')
    s,r = list(state[:n]),list(state[n:])
    rows = []
    for label in requests:
        i = int(label)
        y = int(s[i])
        z = r[y]
        ok = z==target[i]
        step = '-'
        if not ok:
            step = '1'
            if word and i==special:
                step = word[phase]
                phase = (phase+1)%len(word)
            if step=='1':
                s[i] = str((y+1)%n)
            r[y] = str((int(z)+1)%n)
        rows.append((i,y,z,ok,step,''.join(s),''.join(r),phase))
    return rows,all(r[int(s[i])]==target[i] for i in range(n))


def show(state,requests,word='',phase=0,target='',special=0):
    rows,done = trace(state,requests,word,phase,target,special)
    n = len(state)//2
    expected = target or ''.join(map(str,range(n)))
    print(f'\n起点 {state[:n]} / {state[n:]}   目标 {expected}   请求序列 {requests}')
    if word:
        print(f'请求 {special} 的停走串 {word}   初始指令位置 {phase}')
    print('请求  信号  动作  反馈  第一排  更新后 S / R   下一指令位置')
    for i,y,z,ok,step,s,r,p in rows:
        motion = {'-':'不动','0':'暂停','1':'前进'}[step]
        print(f' {i}     {y}     {z}     {"对" if ok else "错"}    {motion}    {s} / {r}      {p if word else "-"}')
    print('全部请求都正确' if done else '尚未全对')


def verify():
    a,ok = trace('012120','012')
    if not ok or [s+r for *_,s,r,p in a]!=['112220','122200','120201']:
        raise ValueError('three-step solution')
    b,ok = trace('012120','001112022')
    if ok or any(t[3] for t in b) or b[-1][5:7]!=('012','120'):
        raise ValueError('fair cycle')
    c,ok = trace('000000','100111001','001')
    if not ok or c[-1][5:7]!=('120','201') or any(t[3] for t in c):
        raise ValueError('learned code')
    # Change the names of the physical inputs and keep the objective hidden.
    d,ok = trace('000000','022000220','001',target='120',special=2)
    if not ok or d[-1][5:7]!=('201','201'):
        raise ValueError('renaming')
    return True


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('state',nargs='?')
    parser.add_argument('requests',nargs='?')
    parser.add_argument('--word',default='')
    parser.add_argument('--phase',default=0,type=int)
    parser.add_argument('--target',default='')
    parser.add_argument('--special',default=0,type=int)
    args = parser.parse_args()
    if args.state is None and args.requests is None:
        verify()
        show('000000','100111001','001')
        show('012120','012')
        show('012120','001112022')
    elif args.state and args.requests:
        show(**vars(args))
    else:
        parser.error('Supply both the state and the requests')
