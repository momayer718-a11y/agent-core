"""Post-census proof construction, including varying lengths and a blind T."""
from bench import emit
from grip import build, replay
from itertools import product
from weave import paths


def paired(group):
    """Use only the order's required moves. Gives an optimal exact-tail word."""
    if not group or min(group) < 2:
        raise ValueError("expected a nonempty sequence of group lengths >= 2")
    a = [n+1 for n in group]
    # U_i at (end i, one before end i), V_i one ahead in X.
    chunks = ["01"*(a[0]-1) + "02"]
    i = 1
    while len(a)-i >= 3:
        chunks.append("01"*(a[i]+1) + "2")             # U_i -> V_(i+1)
        chunks.append("10"*(a[i+1]+a[i+2]-1) + "2")    # -> U_(i+3)
        i += 3
    if len(a)-i == 2:
        chunks += ["01"*(a[i]+1) + "2", "10"*(a[i+1]-1) + "1"]
    else:
        if len(a)-i:
            chunks.append("01"*a[i] + "2")
        chunks.append("1")
    return "".join(chunks)


def controller(group):
    """Return the required shipping length and a table for three blind lanes."""
    word = paired(group)
    p = word.count("2")
    routes = paths([group, group, []], p)
    table, clash = build(routes, 7, list(map(int, word)))
    assert not clash
    replay(routes, 7, table)
    return p, table


def revisit():
    for k in range(2, 8):
        for group in product((2, 3), repeat=k):
            if len(set(group)) == 1:
                continue
            p, _ = controller(group)
            yield dict(g=group, p=p, word=paired(group))


if __name__ == "__main__":
    emit(revisit())
