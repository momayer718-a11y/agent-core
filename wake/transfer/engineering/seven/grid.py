"""Independent interface checks by column scans and by combinations."""

from itertools import combinations, permutations, product

from maskvote import votes


def expected(mask, eligible):
    yes = [p["id"] for p in eligible if p["gain"]]
    no = [p["id"] for p in eligible if not p["gain"]]
    states = {(False, False): "unseen", (True, False): "gain",
              (False, True): "other", (True, True): "mixed"}
    return dict(mask=mask, gain=yes, other=no, state=states[bool(yes), bool(no)])


def small(width):
    masks = [list(s) for n in range(width+1) for s in permutations(range(width), n)]
    alphabet = list(product(masks, (False, True)))
    count = 0
    for size in range(3):
        for packet in product(alphabet, repeat=size):
            peers = [dict(id=str(i), different=m, gain=g) for i, (m, g) in enumerate(packet)]
            result = votes(width, masks, peers)
            for m, answer in zip(masks, result, strict=True):
                matching = [p for p in peers if not any(j in p["different"] for j in m)]
                if answer != expected(m, matching):
                    raise ValueError((width, packet, m, answer))
            count += 1
    return count, count*len(masks)


def sets(universe):
    for n in range(len(universe)+1):
        yield from combinations(universe, n)


def large():
    columns = list(range(12))
    masks = [list(s) for s in sets(columns)]
    peers = {tuple(m): dict(id="p"+str(i), different=m, gain=i % 3 == 0)
             for i, m in enumerate(masks)}
    observed = votes(12, masks, list(peers.values()))
    total = 0
    for m, answer in zip(masks, observed, strict=True):
        free = [j for j in columns if j not in m]
        matched = [peers[subset] for subset in sets(free)]
        if answer != expected(m, matched):
            raise ValueError(m)
        total += len(matched)
    if total != 3**12:
        raise ValueError(total)
    return len(masks), len(peers), total


def check():
    return [small(w) for w in range(5)], large()


if __name__ == "__main__":
    print(check())
