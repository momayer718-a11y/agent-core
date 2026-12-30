"""Collect matching precedents for every supplied combination of columns."""

import re


_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_KEYS = frozenset(("id", "different", "gain"))


def _bits(width, columns):
    if type(columns) is not list:
        raise ValueError("expected a list of columns")
    result = 0
    for index in columns:
        if type(index) is not int or not 0 <= index < width:
            raise ValueError("invalid column")
        bit = 1 << index
        if result & bit:
            raise ValueError("duplicate column")
        result |= bit
    return result


def _targets(bins, allowed):
    # Use the shorter of a scan of requested sets and a submask walk.
    if len(bins) <= 1 << allowed.bit_count():
        return [pair for key, pair in bins.items() if key & allowed == key]
    found = []
    subset = allowed
    while True:
        if subset in bins:
            found.append(bins[subset])
        if not subset:
            return found
        subset = (subset - 1) & allowed


def votes(width, masks, peers):
    """Keep peers differing only outside each mask, in the original order."""
    if type(width) is not int or not 0 <= width <= 12:
        raise ValueError("invalid width")
    if type(masks) is not list or type(peers) is not list:
        raise ValueError("expected lists of masks and peers")
    keys = [_bits(width, columns) for columns in masks]
    bins = {key: ([], []) for key in keys}
    cache = {}
    seen = set()
    full = (1 << width) - 1
    for peer in peers:
        if (type(peer) is not dict or any(type(k) is not str for k in peer)
                or peer.keys() != _KEYS):
            raise ValueError("expected id, different and gain")
        name = peer["id"]
        if type(name) is not str or not _ID.fullmatch(name) or name in seen:
            raise ValueError("invalid or duplicate id")
        seen.add(name)
        if type(peer["gain"]) is not bool:
            raise ValueError("gain must be a boolean")
        different = _bits(width, peer["different"])
        if different not in cache:
            cache[different] = _targets(bins, full ^ different)
        slot = 0 if peer["gain"] else 1
        for pair in cache[different]:
            pair[slot].append(name)

    result = []
    for mask, key in zip(masks, keys):
        gain, other = bins[key]
        if gain and other:
            state = "mixed"
        elif gain:
            state = "gain"
        elif other:
            state = "other"
        else:
            state = "unseen"
        result.append({"mask": mask.copy(), "gain": gain.copy(),
                       "other": other.copy(), "state": state})
    return result
