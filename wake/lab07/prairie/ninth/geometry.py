"""Reachability from a broken morning on the six-channel ring or open chain."""


def forecast(h,H,q,links):
    """Return best possible class and one ranking depending only on contacts.

    0..3 denote a,b,c,d. Edge x is 4 and e is 5.
    R permits permanent recovery, F only a temporary return, N no return.
    Assumes the two lateral ports are disconnected and q is at least two.
    """
    assert h[4]==0 and H>=2 and q>=2
    targets = {v+u-5 for u,v in links if 5 in (u,v)}
    assert 1<=len(targets)<=2
    split = bool(targets & {0,2} and targets & {1,3})
    safe = 4 in targets or split
    order = 'ILRPQ' if safe else 'LRIPQ'
    if q==2:
        return 'N',order
    if (h[0] and h[2]) or (h[1] and h[3]):
        return 'R',order
    if not h[5]:
        return 'N',order
    if len(targets)==2 or safe:
        return 'R',order
    # Only e is passable. Its sole neighbor is one of a,b,c,d.
    a, = targets
    first = (H+q-h[5])//(q-1)
    for i,z in enumerate(h[:4]):
        if i!=a and z>first:
            return ('R' if i%2==a%2 else 'F'),order
    return 'N',order
