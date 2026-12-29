"""One travelling punch. Timing and success checks belong to the observer."""
from collections import Counter, deque
from typing import NamedTuple
from growth import fit, least, sources
from hook import distance, rotate, write


MODES = ('rear', 'front', 'reverse', 'left', 'right', 'prime')


class Belt:
    """A star on a strip means it is carrying the punch."""
    __slots__ = ('queue', 'dock', 'mode', 'shut')

    def __init__(self, order, mode):
        self.queue = deque(order)
        self.dock = True
        self.mode = mode
        self.shut = mode == 'prime'

    def launch(self):
        head = self.queue[0]
        if len(head) == 2:
            assert not self.dock
            self.dock = True
            self.queue[0] = head[0]
        return head[0]

    def receive(self, empty):
        x = self.queue.popleft()
        y = ('1' if x == '0' else '0') if empty else x
        if self.shut or not empty or not self.dock or self.mode == 'off':
            self.queue.append(y)
            self.shut = False
            return False
        first = {'left': '0', 'right': '1'}.get(self.mode, x)
        if self.mode == 'reverse':
            first, y = y, first
        if self.mode == 'front':
            first += '*'
        else:
            y += '*'
        self.queue.extend((first, y))
        self.dock = False
        return True


class Result(NamedTuple):
    status: str
    length: int
    shortest: int
    ticks: int
    misses: int
    clean: int
    frozen: int
    slip: int
    growth: tuple
    order: str


def play(tape, seed, mode='rear', sky=None, log=None):
    # Only launch() and receive(empty) act on the machinery.
    p, n = least(tape), len(tape)
    belt = Belt(seed, mode)
    times = []
    last = misses = 0
    for t in range(100001):
        x = belt.launch()
        length = len(belt.queue)
        if belt.dock and not length % p:
            order = ''.join(belt.queue)
            if fit(order, tape, p, t):
                future = rotate(tape[:p], t)*(length//p)
                return Result('fit', length, int(length == p), t, misses, last,
                              distance(order, future), distance(rotate(order, 1), future),
                              tuple(times), order)
        if length >= 128 or t == 100000:
            return Result('size' if length >= 128 else 'ticks', length, 0, t, misses,
                          -1, -1, -1, tuple(times), ''.join(a[0] for a in belt.queue))
        rain = tape[t % n] if sky is None else sky(t)
        empty = x != rain
        if empty:
            misses += 1
            last = t+1
        expanded = belt.receive(empty)
        if expanded:
            times.append(t)
        if log is not None:
            log.append((t, x, rain, int(expanded), ''.join(belt.queue)))
    raise RuntimeError('tick limit')


STATS = 'status,length,shortest,ticks,misses,clean_from,frozen,slip'
BASE = 'n,tape,p,seed,'+STATS+',wait_hex'
SHIFT = ('p,tape,seed,step,before,phase_tape,still_losses,both_losses,'
         'off_length,off_ticks,off_misses,'+STATS+',times')
LONG = 'interval,first,seed,p,'+STATS+',times'


def gaps(times, mode):
    # First digit counts launches before the first expansion. Following
    # digits count launches from return of punch to next use, excluding it.
    at = 0
    digits = []
    for i, tick in enumerate(times, 2):
        lag = tick-at
        assert 0 <= lag < 16
        digits.append(format(lag, 'x'))
        at = tick+i-int(mode == 'front')
    return ''.join(digits)


def show(times):
    return ' '.join(map(str, times))


def shifts(word, seed, state):
    # The observer changes the rain at release, never tells the mechanism.
    phase = word
    p = len(word)
    rows = []
    for step in range(1, 5):
        if state.status != 'fit':
            break
        phase = rotate(phase, state.ticks)
        order = state.order
        before = state.length
        future = rotate(phase, 1)
        still = play(phase, order)
        both = play(future, rotate(order, 1))
        assert still.ticks == both.ticks == 0
        off = play(future, order, 'off')
        assert off.status == 'fit'
        state = play(future, order)
        rows.append((p, word, seed, step, before, future, still.frozen, both.frozen,
                     off.length, off.ticks, off.misses, *state[:8], show(state.growth)))
        phase = future
    return rows


def long_tapes():
    rows = []
    for b in (4, 8, 12, 16, 24, 32, 48, 64):
        for first in (0, 1):
            a = '01' if first == 0 else '10'
            tape = (a*(b//2))+(a[::-1]*(b//2))
            for seed in '01':
                plain, shifted = [], []
                left = play(tape, seed, log=plain)
                right = play(tape, seed, sky=lambda t: a[(t+t//b) % 2], log=shifted)
                assert plain == shifted and left == right
                rows.append((b, first, seed, least(tape), *left[:8], show(left.growth)))
    return rows


def sweep(verbose=False):
    tables, changes = [], []
    for mode in MODES:
        rows = []
        for n, w, p, s in sources(12):
            outcome = play(w, s, mode)
            rows.append((n, w, p, s, *outcome[:8], gaps(outcome.growth, mode)))
            if mode == 'rear' and 2 <= n == p <= 9:
                changes.extend(shifts(w, s, outcome))
        assert len(rows) == 16380
        tables.append(('punch_'+mode, BASE, rows))
        if verbose:
            print(mode, Counter((r[4], r[6], r[2] == 1) for r in rows), flush=True)
    tables.append(('shifts', SHIFT, changes))
    tables.append(('long', LONG, long_tapes()))
    return tables


if __name__ == '__main__':
    records = sweep(True)
    write(records)
    changes = records[-2][2]
    print('shifts', len(changes), Counter((r[3], r[11], r[12]//r[0]) for r in changes))
    print('long', Counter((r[0], r[4], r[5]) for r in records[-1][2]))
