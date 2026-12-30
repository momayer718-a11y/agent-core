"""Local retention and choice. Each item is a gap, wait, preparation and received span."""


def hand(history, style="ends", separate=False):
    pace, habit = history[0][0], history[1][1]
    if style == "erase":
        return pace, habit, ()
    if style == "tail":
        return pace, habit, history[-4:]
    groups = {}
    for row in history:
        gap, wait, prep, span = row
        if gap < pace and (separate or wait == habit) and span is not None:
            saved = groups.setdefault(prep, [])
            if len(saved) == 2:
                saved.pop()
            saved.append(row)
    return pace, habit, tuple(row for group in groups.values() for row in group)


def signals(packet, separate=False):
    pace, habit, rows = packet
    by_work = {}
    for gap, wait, prep, span in rows:
        if gap < pace and (separate or wait == habit) and span is not None:
            by_work.setdefault(prep, []).append(span)
    if len(by_work) != 2:
        return None, None
    fast, slow = sorted(by_work.values(), key=lambda values: values[0])
    if slow[0] == fast[0]:
        return None, None
    # A previously slower example now takes as little time as the fast one.
    own = None if len(slow) < 2 else slow[-1] == fast[0]
    # A previously faster example now takes as long as the slower one.
    peer = None if len(fast) < 2 else fast[-1] == slow[0]
    return own, peer


def combine(own, peer):
    joint = False if False in (own, peer) else (None if None in (own, peer) else True)
    any_one = True if True in (own, peer) else (None if None in (own, peer) else False)
    return dict(own=own, peer=peer, either=any_one, both=joint)


def decide(history, separate=False):
    packet = hand(history, separate=separate)
    result = combine(*signals(packet, separate))
    for method in ("tail", "erase"):
        signals_here = signals(hand(history, method, separate), separate)
        result[method] = combine(*signals_here)["either"]
    result.update(keep=False, stop=True)
    return result
