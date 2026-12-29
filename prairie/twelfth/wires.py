"""Check physical delivery in each single-outlet result. Each side is computed separately."""
from collections import Counter
from feed import wheels, drive, levels, LAYOUT
from tables import launch, table


def deliver(x, s, g, d, how, cap, cam, follower):
    # Feeding a closed port discards the grain. Anything already there can drain.
    n = len(x)
    a, b = 1+max(0,-d), 1+max(0,d)
    final_start = g + max(a,b) + 2*n+1
    fill = jam = count = 0
    for t in range(-2*n, final_start+n):
        near = s[t-a] if cam else x[(t-a)%n]
        far = s[t-b] if follower else x[(t-b)%n]
        add, take = (far, near) if how=="far_in" else (near, far)
        if not jam:
            fill += add
        if take and fill:
            fill -= 1
            count += int(t>=final_start)
        if fill>cap:
            jam = 1
            assert t>=0
    return (jam, count)


def run(write=False):
    stats = Counter()
    for n in range(2,13):
        for u, word in wheels(n):
            s,g = drive(word)
            for d in range(1-n,n):
                for how in LAYOUT:
                    lo, f, b, _ = levels(word,s,g,d,how)
                    for c in range(max(lo,1,min(f,b)),max(f,b)):
                        def pair(left,right,cam=True):
                            return tuple(deliver(word,s,g,d,how,c,cam,w) for w in (left,right))
                        open_lane = (0,sum(word))
                        shut = (1,0)
                        left, right = pair(True,False)
                        assert {left,right} == {open_lane,shut}
                        assert (left==open_lane)==(c>=f)
                        assert pair(False,True)==(right,left)
                        assert pair(False,False,False)==(open_lane,open_lane)
                        # Common release, with or without the interruption
                        assert pair(True,True)==(left,left)
                        assert pair(False,False)==(right,right)
                        stats[n,how,"follower" if left==open_lane else "independent"] += 1
    table("wires","n layout delivered settings",((*k,v) for k,v in sorted(stats.items())),write)
    print("Asymmetric settings, each with reversal and three controls", sum(stats.values()))


if __name__ == "__main__":
    launch(run)
