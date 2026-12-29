"""Compile explicit words and replay a table on synthetic, labelled loads."""

LANES = 'XYT'


def route(groups):
    """Empty slot after each completed move. Slot 0 is the dock."""
    out = [0]
    slot = 0
    for length in groups:
        if type(length) is not int or length < 2:
            raise ValueError("a rotation needs at least two items")
        out.extend(range(slot + 1, slot + length + 1))
        slot += length
        out.append(0)
    return tuple(out)


def observe(hand, holes, light):
    """Use -1 for empty, 0, 1, 2 for holding X, Y, T respectively."""
    view = list(holes)
    if hand >= 0:
        view[hand] = None
    return (hand, *view, None if hand == 2 else light)


def compile_table(x, y, words):
    """One read-only policy for every (p, word) in the input mapping."""
    if not words:
        raise ValueError("empty contract")
    a, b = route(x), route(y)
    table = {}

    def add(key, action):
        if table.setdefault(key, action) != action:
            raise ValueError(("ambiguous observation", key, table[key], action))

    for p, word in words.items():
        if type(p) is not int or p < 0 or word.count('T') != p:
            raise ValueError("bad shipment count")
        lanes = (a, b, range(p + 1))
        pos, holes = [0, 0, 0], [0, 0, 0]
        for letter in word:
            lane = LANES.index(letter)
            if pos[lane] + 1 == len(lanes[lane]):
                raise ValueError("extra move")
            light = int(pos[2] < p)
            target = holes[lane]
            source = lanes[lane][pos[lane] + 1]
            add(observe(-1, holes, light), ('pick', lane, source))
            add(observe(lane, holes, light), ('put', lane, target))
            holes[lane] = source
            pos[lane] += 1
        if any(i + 1 != len(r) for i, r in zip(pos, lanes)):
            raise ValueError("unfinished job")
        add(observe(-1, holes, 0), None)
    return table


def replay(x, y, track_length, p, table):
    """Forget state after each pick and put. Only the checker knows progress."""
    if not 0 <= p <= track_length:
        raise ValueError("track length")
    tracks = (route(x), route(y), range(p + 1))
    racks = [[None] + list(range(1, n + 1))
             for n in (sum(x), sum(y), track_length)]
    expected = [r[:] for r in racks]
    for r, path in zip(expected, tracks):
        for old, new in zip(path, path[1:]):
            r[old], r[new] = r[new], None
    hand, item = -1, None
    done = [0, 0, 0]
    steps = 2 * sum(len(path) - 1 for path in tracks)
    output = []
    for t in range(steps + 1):
        holes = [r.index(None) if i != hand else None for i, r in enumerate(racks)]
        key = observe(hand, holes, int(done[2] < p))
        action = table[key]
        if action is None:
            if t != steps or hand != -1 or racks != expected:
                raise ValueError("wrong stop or contents")
            return ''.join(output)
        op, lane, slot = action
        path, index, rack = tracks[lane], done[lane], racks[lane]
        if index + 1 >= len(path):
            raise ValueError("move past end")
        if hand == -1:
            if op != 'pick' or slot != path[index + 1] or rack[slot] is None:
                raise ValueError("wrong pick")
            hand, item, rack[slot] = lane, rack[slot], None
        else:
            if op != 'put' or lane != hand or slot != path[index] or rack[slot] is not None:
                raise ValueError("wrong put")
            rack[slot], hand, item = item, -1, None
            done[lane] += 1
            output.append(LANES[lane])
    raise ValueError("no stop")
