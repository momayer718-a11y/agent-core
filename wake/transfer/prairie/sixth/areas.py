"""Closed areas of the negative and positive lobes, d >= 1/4, h = 1/4.
Pairs are in ascending friction order. Use rational inputs.
"""
from fractions import Fraction as Q

H = Q(1, 4)


def single(d, f):
    k = 2*f
    t = min((d+H)/(1+k*H), 1/k)
    n = (1+k*H)*t*(1-k*t/2)-H
    p = k*(1-k*H)*t*t/2
    return ((n, p),)


def pair(d, s, f):
    k = s+2*f
    t = min((d+H)/(1+k*H), 1/k)
    y = min(max(d, t), 1/(3*s))
    lag = max(0, ((f-s)*t-3*s*(y-t)/2)/(4+2*s-f))
    nf = (1+k*H)*t*(1-k*t/2)-H
    pf = (k*(1-k*H)*t*t+4*s*t*lag+(4*s*s/k-2*s)*lag*lag)/2
    mid = (4-2*f+s)*lag*lag/4 + (k*H*t-lag)**2
    ns = nf/2 + d/2 - mid - 3*s*(y+lag)**2/4
    ps = pf/2 - mid + 3*s*(y+lag)**2/4
    if d >= 1/(3*s):
        ns = ps
    return ((ns, ps), (nf, pf))
