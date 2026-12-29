"""A common control table for two lanes with the same group sequence."""
from machine import compile_table, route


def limits(groups):
    """Return minimum, maximum, number of totals per label."""
    route(groups)
    if not groups:
        raise ValueError("at least one group per lane")
    k = len(groups)
    return (2*k+2)//3, 2*(sum(groups)+k), 2*(groups[-1]+1)


def label_ranges(groups):
    start, end, width = limits(groups)
    return [(u, min(end, u+width-1)) for u in range(start, end+1, width)]


def _prefix(times, left):
    """End just after a T with X in the last group's first hole and Y docked."""
    k = len(times)
    if left < k:
        packed = 3*(k-left)
        # U1, V2. Each further triple gives one U and one V.
        parts = ['XY'*(times[0]-1)+'XT', 'XY'*(times[1]+1)+'T']
        for j in range(2, packed-1, 3):
            parts += ['YX'*(times[j]+times[j+1]-1)+'T', 'XY'*(times[j+2]+1)+'T']
        parts += ['XY'*t+'T' for t in times[packed-1:-1]]
        return ''.join(parts)
    # Use every V. The projection now has no repeated internal pair.
    segments = ['X'] + ['XY'*t for t in times[:-1]]
    need = left-k
    out = []
    for part in segments:
        extra = min(need, len(part)-1)
        out.extend(c+'T' for c in part[:extra])
        out.append(part[extra:]+'T')
        need -= extra
    return ''.join(out)


def longest(groups, left, right):
    """A witness for the largest total. Remove the last T's for shorter ones."""
    low, high, width = limits(groups)
    if not (type(left) is int and type(right) is int and
            low <= left <= right <= high and right-left < width):
        raise ValueError("outside the recoverable interval contract")
    times = [length+1 for length in groups]
    prefix = _prefix(times, left)
    tail = 'YX'*(times[-1]-1)+'Y'
    need = right-prefix.count('T')
    return prefix + ''.join(c+'T' for c in tail[:need]) + tail[need:]


def truncate(word, p):
    """The following rotations keep their original order."""
    if not 0 <= p <= word.count('T'):
        raise ValueError("not a prefix of the shipments")
    runs = word.split('T')
    return 'T'.join(runs[:p+1]) + ''.join(runs[p+1:])


def policy(groups, left, right):
    """Compile one table. The caller supplies the promised bounds, never p."""
    word = longest(groups, left, right)
    return compile_table(groups, groups, {p:truncate(word, p) for p in range(left, right+1)})
