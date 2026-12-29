"""Explicit high-end schedules, and an insertion bridge from any minimum."""
from machine import route


def _heavy(x, y):
    """Use one separator (T or Y) in every internal X gap."""
    n = sum(y)+len(y)
    special = len(x)-sum(y)-2
    if special > n:
        return None
    # The first arrival at each Y cell, including the initial dock, gets
    # a T at an X dock. The first 'special' Y's also use X dock gaps.
    dock, inside = ['T'], [0, 0]
    for h, spot in enumerate(route(y)[1:], 1):
        if h <= special:
            dock.append('Y')
            inside.append(0)
        else:
            inside[-1] += 1
        if spot:
            dock.append('T')
            inside.append(0)
    assert len(inside) == len(x)
    word = []
    for index, (length, count) in enumerate(zip(x, inside)):
        assert count <= 2
        word.append('X'+'TX'*(length-count)+'YX'*count)
        if index < len(dock):
            word.append(dock[index])
    return ''.join(word)


def _balanced(x, y):
    # Partition Y at distinct non-docks. Mark one position in every
    # group if possible, otherwise in all but the last.
    path = route(y)
    picks = [i for i in range(1, len(path)) if path[i-1] == 0][:len(x)-1]
    chosen = set(picks)
    for i, cell in enumerate(path):
        if len(chosen) == len(x)-1:
            break
        if cell:
            chosen.add(i)
    points = [0]+sorted(chosen)+[len(path)-1]
    assert len(points) == len(x)+1
    pieces = []
    for length, u, v in zip(x, points, points[1:]):
        docks = [i for i in range(u, v+1) if path[i] == 0]
        if len(docks) == 2:
            split = docks[0]+1
            part = 'X'+'Y'*(split-u)+'X'+'Y'*(v-split)+'X'*(length-1)
        else:
            part = 'X'+'Y'*(v-u)+'X'*length
        # Omit the two T's at turns. At worst those turns are adjacent.
        omitted = {0, part.rindex('Y')}
        pieces.append(''.join(c+('' if t in omitted else 'T') for t, c in enumerate(part)))
    return ''.join(pieces)


def high_base(x, y):
    """A successful seed for all large totals. None proves impossibility."""
    if not x or not y:
        raise ValueError("nonempty sequences required")
    route(x)
    route(y)
    if len(x) < len(y):
        word = high_base(y, x)
        return word.translate(str.maketrans('XY', 'YX')) if word else None
    return _heavy(x, y) if len(x)-sum(y) >= 2 else _balanced(x, y)


def augment(x, y, base, total):
    """Add T's at unused projected pairs, keeping all prior T positions."""
    a, b = route(x), route(y)
    locations, fixed, used = {(0, 0):0}, set(), set()
    i = j = 0
    for c in base:
        if c == 'T':
            fixed.add(i+j)
            used.add((a[i], b[j]))
        else:
            i += c == 'X'
            j += c == 'Y'
            locations.setdefault((a[i], b[j]), i+j)
    if not len(used) <= total <= len(locations):
        raise ValueError("seed cannot reach this count")
    extra = [h for key, h in locations.items() if key not in used]
    fixed.update(extra[:total-len(used)])
    letters = list(base.replace('T', '')) + ['']
    return ''.join(('T' if t in fixed else '')+c for t, c in enumerate(letters))
