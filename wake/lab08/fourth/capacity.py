"""Post hoc test of whether a gentler destructive cut leaves enough material."""
from itertools import combinations
from yard import holds, need
from supports import remove, volume, on_target


def capacity(y):
    ids=on_target(y)
    need(set(ids)==set(y["parts"]) and len(ids)==7,"supply")
    need(all(volume(y,[n])==2 for n in ids),"unit volume")
    cases=[]
    for left in range(8):
        intact=0
        total=0
        for chosen in combinations(ids,left):
            z=remove(y,set(ids)-set(chosen))
            total+=1
            intact+=int(holds(z))
        need(intact==(total if left>=3 else 0),"unexpected threshold")
        cases.append(dict(left=left,volume=left*2,total=total,still_holds=intact))
    # h=9 with four units or less: total T lift <=4, O can only get nearer.
    # Lateral splitting conserves volume, including all already-deployed items.
    return dict(seed=y["seed"],cases=cases,
                min_exits_to_break=5,max_volume_after_break=4)
