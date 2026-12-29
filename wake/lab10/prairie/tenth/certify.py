"""Read the growth calendars. Check the return argument and find repeat witnesses."""
from csv import DictReader
from pathlib import Path


HERE = Path(__file__).resolve().parent
HEADER = 'mode,n,tape,p,seed,first_length,first_tick,again_length,again_tick'


def table(name):
    with (HERE/(name+'.csv')).open(encoding='ascii') as f:
        yield from DictReader(f)


def check(ok, what):
    if not ok:
        raise AssertionError(what)


def following(tape, t, length, mode):
    # This calculation uses the external source, never a queue.
    p = len(tape)
    if mode == 'front' and tape[t % p] == tape[(t+length-1) % p]:
        return t+length-1
    for d in range(p+1):
        earlier = tape[(t+d) % p]
        later = tape[(t+d+length) % p]
        if (earlier != later) != (mode == 'reverse' and d == 0):
            return t+length+d
    return None


def calendar(r, mode):
    p = int(r['p'])
    tape = r['tape'][:p]
    if mode == 'prime':
        expected = next((i for i in range(1, p) if tape[i-1] != tape[i]), None)
    else:
        expected = next((i for i in range(p) if tape[i] != r['seed']), None)
    end = int(mode == 'prime' and r['seed'] != tape[0])
    length, dock = 1, 0
    seen = {}
    loop = None
    for length, digit in enumerate(r['wait_hex'], 2):
        tick = dock+int(digit, 16)
        check(tick == expected, (mode, length, expected, r))
        state = length % p, tick % p
        if state in seen and loop is None:
            loop = (*seen[state], length, tick)
        seen[state] = length, tick
        dock = tick+length-int(mode == 'front')
        end = tick+1 if length == 128 else dock
        expected = following(tape, tick, length, mode)
    check(int(r['length']) == length and int(r['ticks']) == end, r)
    if r['status'] == 'size':
        check(length == 128 and expected is not None, r)
        # A reverse assembly has a direct last-strip obstruction.
        # Its calendar need not show a repetition within this cap.
        check(mode == 'reverse' or loop is not None, r)
    else:
        check(r['status'] == 'fit' and expected is None and loop is None, r)
    if mode in ('rear', 'left', 'right', 'prime') and p > 1:
        check(length == p and 2*end <= 3*p*p-5*p+4, r)
    return loop


def sweep():
    witnesses = []
    modes = ('rear', 'left', 'right', 'prime', 'front', 'reverse')
    for group in zip(*(table('punch_'+m) for m in modes), strict=True):
        ref = group[0]
        for mode, r in zip(modes, group, strict=True):
            keys = ('n', 'tape', 'p', 'seed')
            check(all(r[k] == ref[k] for k in keys), r)
            if mode in ('left', 'right'):
                check(r['wait_hex'] == ref['wait_hex'] and r['ticks'] == ref['ticks'], r)
            repeat = calendar(r, mode)
            if r['status'] == 'size':
                witnesses.append((mode, *(r[k] for k in keys), *(repeat or ('',)*4)))
    return [('cycles', HEADER, witnesses)]


if __name__ == '__main__':
    from hook import write
    records = sweep()
    write(records)
    print('latest second occurrence', max(r[-2] for r in records[0][2] if r[0] == 'front'))
