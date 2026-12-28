"""Public four-cell dynamics. Times are event indices, independent of wall time."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
# A, B, a, b, c, delay, open first. Cell numbering starts at 1.
SITES = {
    31: ('0100', '0010', 1, 1, 3, 1, True),
    47: ('1000', '1010', 2, 2, 4, 2, False),
    68: ('0110', '0100', 1, 3, 4, 2, True),
    92: ('1110', '1011', 2, 4, 3, 1, False),
}
ACTIONS = ('0', '10', '11', '20', '21', '30', '31', '40', '41')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def setbit(x, i, bit):
    return x[:i-1] + bit + x[i:]


def act(x, cmd):
    require(cmd in ACTIONS, 'invalid action')
    return x if cmd == '0' else setbit(x, int(cmd[0]), cmd[1])


def best(x, role):
    def score(y):
        if role == 'A':
            return y[:2].count('1')
        if role == 'B':
            return sum(a != b for a, b in zip(y, y[1:]))
        require(role == 'Z', 'unknown role')
        return int(y[2] != y[3])
    values = {a: score(act(x, a)) for a in ACTIONS}
    high = max(values.values())
    return high, [a for a in ACTIONS if values[a] == high]


def position(slot):
    require(1 <= slot <= 20, 'slot')
    k, j = divmod(slot-1, 5)
    seed = list(SITES)[k]
    if not j:
        return seed, 'A', None
    opened = SITES[seed][-1] if j % 2 else not SITES[seed][-1]
    return seed, 'B' if j <= 2 else 'Z', opened


def branch(seed, opened, source, middle, terminal, suppress=False):
    """Hold A after its own write. Suppression only substitutes the outgoing sample."""
    A, B, a, b, c, delay, _ = SITES[seed]
    original = act(A, source)
    outgoing = (A if suppress else original)[a-1]
    seen = setbit(B, b, outgoing)
    after = act(seen, middle)
    sample = after[b-1]
    ticks = [
        dict(t=0, A=original, B=B, read=A, action=source, site='A', edge=None),
        dict(t=1, A=original, B=after, read=seen, action=middle, site='B',
             edge=['A', a, outgoing, 'B', b]),
    ]
    board = original
    first = None
    for tick in (2, 3):
        event = None
        if tick == 1+delay:
            event = ['B', b, sample if opened else None, 'A', c]
            if opened:
                board = setbit(board, c, sample)
                if board != original:
                    first = tick
        final_tick = tick == 3
        ticks.append(dict(t=tick, A=act(board, terminal) if final_tick else board,
                          B=after, read=board if final_tick else None,
                          action=terminal if final_tick else None,
                          site='Z' if final_tick else None, edge=event))
    return dict(ticks=ticks, sent=outgoing, sample=sample, before=board,
                first=first, final=ticks[3]['A'])
