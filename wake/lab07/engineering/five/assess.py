"""Outside scoring. Nothing in this module is an observer input."""

from collections import Counter

from field import check, masks, name


def stats(rows):
    result = []
    for side in rows:
        elapsed = [f - a for a, t, b, f in side]
        result.append([sum(elapsed), max(elapsed), sum(x > 5 for x in elapsed)])
    return result


def first(bits):
    return (bits & -bits).bit_length() - 1 if bits else None


def aligned(scene):
    return sum((scene.arrival(0, i) == scene.arrival(1, i)) << i for i in range(scene.n))


def changes(scene, world, base, trial):
    before, after = stats(base), stats(trial)
    score = Counter()
    delta = [[x - y for x, y in zip(old, new)] for old, new in zip(before, after)]
    score["runs"] = 1
    score["joint"] = int(all(t > 0 and w >= 0 and l >= 0 for t, w, l in delta))
    score["hurt"] = int(any(min(side) < 0 for side in delta))
    score["totals_both_down"] = int(all(t > 0 for t, w, l in delta))
    score["worse_tail"] = int(any(w < 0 for t, w, l in delta))
    score["more_late"] = int(any(l < 0 for t, w, l in delta))
    net = sum(t for t, w, l in delta)
    score["net"] = net
    score["net_positive_hurt"] = int(net > 0 and score["hurt"])
    score["neutral_pair"] = int(not score["joint"] and not score["hurt"])
    score["jobs"] = 2 * scene.n
    score["service"] = 4 * scene.n
    saved = lost = 0
    faster = []
    slower = []
    for s in range(2):
        for i, ((a, t, b, f), (aa, tt, bb, ff)) in enumerate(zip(base[s], trial[s])):
            check(a == aa == scene.arrival(s, i) and f - b == ff - bb == 2 and t == a, "job change")
            if f < ff:
                lost += ff - f
                slower.append((a, name(s, i), i))
            if f > ff:
                saved += f - ff
                faster.append((a, name(s, i), i))
            score["queue"] += bb - tt
            score["old_queue"] += b - t
            score["outside"] += tt - aa
    check(net == saved - lost == score["old_queue"] - score["queue"] - score["outside"], "accounting")
    score["saved"] = saved
    score["lost"] = lost
    score["slower_jobs"] = len(slower)
    score["faster_jobs"] = len(faster)
    score["unchanged_jobs"] = 2 * scene.n - len(slower) - len(faster)
    score["no_slower"] = int(not lost)
    score["joint_no_slower"] = int(score["joint"] and not lost)
    score["joint_with_slower"] = score["joint"] - score["joint_no_slower"]
    score["all_same"] = int(not lost and not saved)
    score["zero_with_trade"] = int(net == 0 and lost > 0)
    score["door_shift"] = int(net == 0 and score["outside"] > 0)
    score["queue_down_no_net"] = int(score["old_queue"] > score["queue"] and net <= 0)
    x, y = masks(trial)
    meet = aligned(scene)
    diff = x ^ y
    split = meet & diff
    useful = split if world == "press" else 0
    can = (meet & ~1) if world == "press" else 0
    score["different"] = int(bool(diff))
    score["aligned_split"] = int(bool(split))
    score["used"] = int(bool(useful))
    score["opportunity"] = int(bool(can))
    score["unused"] = int(bool(can) and not useful)
    score["actions"] = int(bool(x | y))
    score["helpful_waits"] = useful.bit_count()
    score["costly_waits"] = score["outside"] - score["helpful_waits"]
    score["missed_solo"] = 2 * (can & ~(x | y)).bit_count()
    score["any_costly"] = int(score["costly_waits"] > 0)
    score["both_waits"] = (x & y).bit_count()
    score["both_wait_align"] = (x & y & meet).bit_count()
    score["one_wait_off"] = (diff & ~meet).bit_count()
    for s, mask in enumerate((x, y)):
        check(delta[s][0] == scene.cost * useful.bit_count() - mask.bit_count(), "savings identity")
    one = min(slower) if slower else None
    two = min(faster) if faster else None
    events = dict(act=first(x | y), completion=min(slower + faster)[2] if slower or faster else None,
                  split=first(diff), aligned=first(split), effective=first(useful),
                  harm=one[1] if one else None, gain=two[1] if two else None)
    return score, events


def shifts(mask, n):
    """Rightward shifts in chronological order. The first bit never moves."""
    check(mask & 1 == 0, "first action changed")
    live = (1 << n) - 2
    out = []
    for _ in range(n - 1):
        out.append(mask)
        mask = ((mask << 1) & live) | ((mask >> (n - 1)) << 1)
    check(out[0] == mask, "rotation")
    return out


def above(room, action, pulse, full):
    # Bits where the sum of two one-tick charges exceeds the available room.
    if room < 0:
        return full
    if room == 0:
        return action | pulse
    if room == 1:
        return action & pulse
    return 0


def rotation_wins(scene, world, base, actions):
    """Exact joint outcome of every common and independent circular shift."""
    a, b = actions
    left, right = shifts(a, scene.n), shifts(b, scene.n)
    old = stats(base)
    meet = aligned(scene)
    full = (1 << scene.n) - 1
    budget = max(a.bit_count(), b.bit_count())

    def prep(s, act):
        pulse = 1 << scene.at if s == scene.side else 0
        worst = old[s][1] - 2
        return (above(worst, act, pulse, full), above(worst - scene.cost, act, pulse, full),
                above(3, act, pulse, full), above(3 - scene.cost, act, pulse, full))

    danger = [{act: prep(s, act) for act in variants}
              for s, variants in enumerate((left, right))]

    def ok(s, act, blocked):
        a0, a1, b0, b1 = danger[s][act]
        if (blocked & a1) | (~blocked & a0):
            return False
        return ((blocked & b1) | (~blocked & b0)).bit_count() <= old[s][2]

    def win(x, y):
        if world != "press":
            return 0
        split = meet & (x ^ y)
        if scene.cost * split.bit_count() <= budget:
            return 0
        blocked = meet ^ split
        return int(ok(0, x, blocked) and ok(1, y, blocked))

    results = {(x, y): win(x, y) for x in set(left) for y in set(right)}
    common = sum(results[x, y] << i for i, (x, y) in enumerate(zip(left, right)))
    freq = Counter(left), Counter(right)
    independent = sum(w * freq[0][x] * freq[1][y] for (x, y), w in results.items())
    return common, independent
