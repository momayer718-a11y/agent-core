"""Separate calibration check. No use of the bench implementation or its solver."""
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

HOME = Path(__file__).resolve().parent


def verify(cal):
    counts = {k:Counter() for k in ['known','test_first','min_exact','unmoved']}
    by = {}
    for k in range(8):
        full = 0
        for blocked in combinations(range(1,8), k):
            # A state records only how many stones have left rest and the sum
            # of their unflipped projections. A flip can lower it by one.
            layers = [{0}]
            for i in range(6):
                layers.append({s+x for s in layers[-1] for x in range(1,8) if x not in blocked})
            for load in range(8,13):
                prices = [0]+[1000]*6
                exact = []
                for n,states in enumerate(layers):
                    for s in states:
                        flips = min(n,max(0,2*s-load))
                        error = abs(2*s-flips-load)
                        if error==0:
                            exact.append(n+flips)
                        for trips in range(1,7):
                            prices[trips] = min(prices[trips], n+flips+trips*(6+error))
                counts['min_exact'][str(min(exact,default=None))] += 1
                for key,allow in [('known',41),('test_first',38)]:
                    top = max(t for t,val in enumerate(prices) if val<=allow)
                    counts[key][str(9*top)] += 1
                full += int(prices[6]<=38)
                counts['unmoved'][str(9*(41//(load+6)))] += 1
        by[str(k)]=full
    assert dict(counts)==cal['distributions'] and by==cal['full_after_test_by_closed_count']
    assert cal['tests']==dict(masks=128, mask_load=640, mirrored_pre=128*5*2*7,
                              mirrored_haul=64*5*2*7, denial_cases=7)
    assert [cal[k] for k in ('planned','returned','sealed')]==[0]*3
    order = ['2689A 3911A 1427A', '2689SDI 1427SID 3911IDS','1427DIS 2689DIS 3911DIS',
             '1427DSI 2689DSI 3911SDI','2689ZWF 3911FWZ 1427FWZ']
    ores = {1427:('R',[9,11,10,12,8]),2689:('L',[8,12,11,9,10]),3911:('L',[10,11,8,12,9])}
    expected=[]
    for wave,groups in enumerate(order):
        for group in groups.split():
            seed=int(group[:4])
            rich,loads=ores[seed]
            for arm in group[4:]:
                expected.append(dict(slot=1+len(expected),seed=seed,wave=wave,arm=arm,
                                     load=loads[wave],rich={'R':'L','L':'R'}[rich] if arm=='W' else rich))
    assert expected==cal['schedule']
    return len(expected)


if __name__=='__main__':
    print('Independent price and allocation check:', verify(json.loads((HOME/'calibration.json').read_text())))
