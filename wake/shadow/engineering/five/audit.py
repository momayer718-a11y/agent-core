"""Independent replay from the public calendars and decisions. Standard library only."""

from collections import Counter, defaultdict
from itertools import product
from functools import lru_cache
from pathlib import Path
import csv
import json

HERE = Path(__file__).resolve().parent
PLANTS = ("port0", "port1", "power")
COMMON = ("now", "fixed", "erase", "blind", "wrongA", "A", "shiftA")


def require(condition, details):
    if not condition:
        raise ValueError(details)


def records(name):
    with (HERE / name).open() as file:
        yield from csv.DictReader(file)


def get(name):
    return json.loads((HERE / name).read_text())


def strings(n):
    return [format(x, f"0{n}b") for x in range(2**n)]


def timeline(s):
    return [i*12 + int(b) for i, b in enumerate(s*6)]


def decode(mask, n):
    require(mask == format(int(mask, 16), "x") and int(mask, 16) < 2**n, ("mask", mask))
    return list(map(int, format(int(mask, 16), f"0{n}b")[::-1]))


def physical(plant, times, bits):
    return _calendar(plant, tuple(map(tuple, times)), tuple(map(tuple, bits)))


@lru_cache(maxsize=256)
def _calendar(plant, times, bits):
    # Rebuild on an absolute calendar with a single starter or two protected starts.
    n = len(times[0])
    visits = defaultdict(list)
    output = [[None] * n for _ in (0, 1)]
    for side, (dates, choices) in enumerate(zip(times, bits)):
        for j, (a, w) in enumerate(zip(dates, choices, strict=True)):
            visits[a+w].append((side, j))
    free = 0
    for tick, tasks in sorted(visits.items()):
        for side, j in sorted(tasks, reverse=plant == "port1"):
            if plant == "power":
                begin = tick + (3 if len(tasks) == 2 else 0)
            else:
                begin = max(free, tick)
                free = begin+1
            output[side][j] = begin + 2 - times[side][j]
    return output


def price(key, address, acts, costs, j):
    # Directly gather the actual past returns to this cell without online sums.
    fast = [costs[k] for k in range(2, j) if address[k] == key and not acts[k]]
    slow = [costs[k] for k in range(2, j) if address[k] == key and acts[k]]
    if not slow:
        slow = [3]
    return int(bool(fast) and sum(fast)*len(slow) > sum(slow)*len(fast))


def check_a(arm, local, acts, costs):
    if arm in ("erase", "now"):
        return [0]*len(acts)
    if arm == "fixed":
        return [0, 0] + [1]*(len(acts)-2)
    keys = [0, 0] + [int(arm != "blind" and local[k-1]*2 > local[k]+local[k-2])
                     for k in range(2, len(acts))]
    addresses = [k ^ int(arm == "wrongA") for k in keys]
    return [0, 0] + [price(keys[j], addresses, acts, costs, j) for j in range(2, len(acts))]


def score(original, actual, acts):
    n = len(acts[0])
    net_side, tail, late = [], [], []
    for x, y in zip(original, actual):
        net_side.append(sum(x)-sum(y))
        tail.append(max(x)-max(y))
        late.append(sum(i <= 4 for i in y)-sum(i <= 4 for i in x))
    net = sum(net_side)
    ok = min(net_side) > 0 and min(tail+late) >= 0
    harmed = min(net_side+tail+late) < 0
    transfer = max(net_side) > 0 and not net
    dif = [[original[d][i]-actual[d][i] for d in (0, 1)] for i in range(n)]
    good = sum(max(x, 0) for p in dif for x in p)
    bad = good-net
    def pos(test):
        return min((i+1 for i in range(n) if test(i)), default=0)
    wait = pos(lambda i: acts[0][i]+acts[1][i])
    separate = pos(lambda i: acts[0][i] ^ acts[1][i])
    changed = pos(lambda i: dif[i] != [0, 0])
    win = pos(lambda i: max(dif[i]) > 0)
    row = dict(wait=wait, split=separate, effect=changed, gain=win, joint=ok,
               clean=not bad, hurt=harmed, shift=transfer, net=net)
    metrics = dict(worlds=1, joint=ok, clean=not bad, clean_joint=ok and not bad,
                   hurt=harmed, shift=transfer, net_down=net > 0, net_down_failed=net > 0 and not ok,
                   saved=good, lost=bad, late_delta=-sum(late), tail_up=min(tail) < 0,
                   active=bool(wait), different=bool(separate), effect=bool(changed), gain=bool(win),
                   first_win=win == wait and win > 0, none=wait == changed == 0)
    return row, metrics


def check_logs(log, summary, sizes, extra=()):
    targets = {(str(k), plant, u, v, arm) for k in sizes
               for plant, u, v, arm in product(PLANTS, strings(k), strings(k), COMMON+extra)}
    totals = defaultdict(Counter)
    tapes = {}
    for item in records(log):
        key = tuple(item.pop(f) for f in "size plant u v arm".split())
        targets.remove(key)
        size, plant, u, v, arm = key
        dates = [timeline(u), timeline(v)]
        n = int(size)*6
        actions = [decode(item.pop(slot), n) for slot in "xy"]
        require(not any(a[0] or a[1] for a in actions), "first two must be immediate")
        baseline = physical(plant, dates, [[0]*n]*2)
        actual = physical(plant, dates, actions)
        for d, a in enumerate(actions):
            if arm.startswith("shift"):
                src = tapes[key[:4]+(arm[-1],)][0][d]
                expected = src[:2] + [src[2+(j-3) % (n-2)] for j in range(2, n)]
            elif arm in COMMON:
                expected = check_a(arm, dates[d], a, actual[d])
            else:
                expected = check_b(key, d, dates[d], a, actual[d], tapes)
            require(a == expected, ("decision", key, d, a, expected))
        if arm in ("A", "B"):
            tapes[key] = (actions, actual)
        estimates, counts = score(baseline, actual, actions)
        require(estimates == {k: int(v) for k, v in item.items()}, ("evaluation", key))
        totals[size, plant, arm].update(counts)
    require(not targets, "missing calendars")
    for item in records(summary):
        key = tuple(item.pop(f) for f in ("size", "plant", "arm"))
        require(dict(totals.pop(key)) == {k: int(v) for k, v in item.items()}, ("totals", key))
    require(not totals, "missing totals")
    return tapes


def check_forks():
    evidence = get("forks.json")
    counts = Counter()
    samples = evidence["examples"].copy()
    for focal, u, v in product(range(2), strings(4), strings(4)):
        counts["pairs"] += 1
        histories = []
        totals = []
        for bit in "01":
            when = [timeline(u+"0")[:5], timeline(v+bit)[:5]][::1-2*focal]
            table = []
            for action in range(2):
                choices = [[0]*5, [0]*5]
                choices[focal][-1] = action
                cost = physical("power", when, choices)
                table.append(list(map(sum, cost)))
                histories.append(dict(arrivals=when[focal], actions=choices[focal][:4],
                                      returns=[a+c for a, c in zip(when[focal][:4], cost[focal][:4])]))
            totals.append(table)
        counts["identical"] += all(h == histories[0] for h in histories)
        effects = [[b[0]-a[0], b[1]-a[1]] for a, b in totals]
        counts["opposite"] += all(e < 0 for e in effects[0]) and all(e > 0 for e in effects[1])
        if u == v == "0000":
            require(samples.pop(str(focal)) == dict(own=u, peer=v, local=histories[0],
                                                    totals=totals, delay_minus_now=effects), "fork example")
    require(not samples and counts == evidence["counts"] and set(counts.values()) == {512}, "forks")


EXTRA = ("B", "wrongB", "ignore", "mirror", "gate", "shiftB", "slotB")


def permitted(arm, local, costs):
    gaps = [b-a for a, b in zip(local, local[1:])]
    flags = [0, 0]
    for j in range(2, len(local)):
        test = gaps[j-1] + (2 if arm == "mirror" else -2)
        # With these binary calendars, seeing the other endpoint certifies the span.
        flags.append(int(test in gaps[:j] and (costs[j-1] == 2 or arm == "ignore")))
    return flags


def check_b(key, d, local, acts, costs, tapes):
    arm = key[-1]
    if arm == "slotB":
        actions, actual = tapes[key[:4]+("B",)]
        dates = [i for i, flag in enumerate(permitted("B", local, actual[d])) if flag]
        shifted = [0]*len(acts)
        for j, pos in enumerate(dates):
            shifted[dates[(j+1) % len(dates)]] = actions[d][pos]
        require(sum(shifted) == sum(actions[d]), "slot budget")
        return shifted
    keys = permitted(arm, local, costs)
    if arm == "gate":
        return keys
    addresses = [k ^ int(arm == "wrongB") for k in keys]
    return [int(keys[j] and price(1, addresses, acts, costs, j)) for j in range(len(acts))]


def audit_power():
    data = get("pairs.json")
    totals, examples = defaultdict(Counter), {}
    for item in records("decisions.csv"):
        arm, size, u, v = (item[k] for k in ("arm", "size", "u", "v"))
        if item["plant"] != "power" or arm not in ("A", "B", "ignore", "mirror", "gate"):
            continue
        times = [timeline(u), timeline(v)]
        n = 6*int(size)
        masks = [decode(item[k], n) for k in "xy"]
        base = physical("power", times, [[0]*n]*2)
        elapsed = physical("power", times, masks)
        costs = totals[size+"_"+arm]
        costs["holds"] += sum(map(sum, masks))
        costs["double_holds"] += sum(x and y for x, y in zip(*masks))
        collides = [elapsed[0][i]-masks[0][i] > 2 for i in range(n)]
        costs["new_clashes"] += sum(x == 2 and y for x, y in zip(base[0], collides))
        costs["avoided"] += sum(x == 5 and not y for x, y in zip(base[0], collides))
        costs["unneeded"] += sum(t == 2 and a != b for t, a, b in zip(base[0], *masks))
        costs["late_up"] += any(sum(k > 4 for k in row) > base[0].count(5) for row in elapsed)
        for label, bit in (("joint", item["joint"] == "1"), ("hurt", item["hurt"] == "1"),
                           ("net_down_failed", item["joint"] == "0" and int(item["net"]) > 0)):
            if bit:
                examples.setdefault(f"{size}_{arm}_{label}",
                                    dict(u=u, v=v, actions=masks, elapsed=elapsed, base=base))
    require(examples == data["examples"], "example coverage")
    require({k: dict(v) for k, v in totals.items()} == data["power"], "risk estimates")
    for n in (4, 5):
        joint_sets = {a: set() for a in ("B", "gate", "slotB")}
        for row in records("decisions.csv"):
            if row["size"] == str(n) and row["plant"] == "power" and row["joint"] == "1":
                if row["arm"] in joint_sets:
                    joint_sets[row["arm"]].add((row["u"], row["v"]))
        require(joint_sets["B"] == joint_sets["gate"] == joint_sets["slotB"], "joint sets")
    # Serial starter: postponing a tie transfers a tick to the former winner.
    for d in (0, 1):
        dates = [[0, 12, 24]]*2
        plan = [[0]*3 for _ in range(2)]
        base = physical("port"+str(d), dates, plan)
        plan[d][2] = 1
        trial = physical("port"+str(d), dates, plan)
        require([trial[j][2]-base[j][2] for j in (d, 1-d)] == [1, -1], "serial transfer")


def audit_transplants(tapes):
    targets = {(key, d) for key in tapes for d in (0, 1)}
    totals = defaultdict(Counter)
    for row in records("swaps.csv"):
        key = tuple(row[f] for f in "size plant u v arm".split())
        size, plant, u, v, arm = key
        n = 6*int(size)
        d, reported = int(row["owner"]), int(row["k"])
        targets.remove((key, d))
        acts, costs = tapes[key]
        item = totals["_".join((size, plant, arm))]
        stop = min((i for i in range(n) if acts[0][i] + acts[1][i]), default=n)
        require(reported == (stop+1 if stop < n else 0), "first delay")
        if d == 0:
            item["worlds"] += 1
            item["active" if stop < n else "silent"] += 1
        donor = None
        if stop == n or not acts[d][stop]:
            status = "none" if stop == n else "peer"
        else:
            peer = (u, v)[1-d]
            for word in strings(int(size)):
                if (word*6)[stop] != (peer*6)[stop]:
                    continue
                new = [u, v]
                new[1-d] = word
                alt, fees = tapes[size, plant, *new, arm]
                if (not sum(alt[0][:stop]+alt[1][:stop]) and not alt[d][stop]
                        and costs[d][:stop] != fees[d][:stop]):
                    donor = word
                    break
            status = "missing" if donor is None else "moved"
        require(status == row["status"], ("status", key))
        item[status] += 1
        if not donor:
            require(not any(row[k] for k in "donor x y focal peer total0 total1 joint".split()),
                    "non-empty placeholder")
            continue
        require(donor == row["donor"], "donor order")
        revised = [decode(row[x], n) for x in "xy"]
        dates = [timeline(u), timeline(v)]
        post = physical(plant, dates, revised)
        require(not revised[d][stop] and revised[1-d][stop] == acts[1-d][stop], "change only one choice")
        for idx in (0, 1):
            require(revised[idx][:stop] == acts[idx][:stop] and post[idx][:stop] == costs[idx][:stop],
                    "physical prefix changed")
            seen = fees[d][:stop]+post[d][stop:] if idx == d else post[idx]
            if arm == "A":
                pred = check_a(arm, dates[idx], revised[idx], seen)
            else:
                pred = check_b(key, idx, dates[idx], revised[idx], seen, tapes)
            require(pred == revised[idx], "wrong response to the donated past")
        base = physical(plant, dates, [[0]*n]*2)
        before = score(base, costs, acts)[0]["joint"]
        after = score(base, post, revised)[0]["joint"]
        delta = [post[j][stop]-costs[j][stop] for j in (d, 1-d)]
        final = [sum(y)-sum(x) for x, y in zip(costs, post)]
        require([*delta, *final, int(after)] ==
                [int(row[k]) for k in "focal peer total0 total1 joint".split()], "transplant price")
        item["immediate_changed"] += any(delta)
        item["own_better"] += delta[0] < 0
        item["own_worse"] += delta[0] > 0
        item["sum_changed"] += any(final)
        item["joint_lost"] += before and not after
        item["joint_gained"] += after and not before
    require(not targets, "missing transplant cases")
    require({k: dict(v) for k, v in totals.items()} == get("pairs.json")["swaps"], "transplant totals")


def bits(series):
    return int(series[::-1], 2)


def positions(mask):
    while mask:
        bit = mask & -mask
        yield bit
        mask -= bit


def action_list(mask, n):
    return [(mask >> j) & 1 for j in range(n)]


def power_masks(a, b, x, y, full):
    # Equality of the two low bits and of the two carries in phase+action.
    return full & ~(a ^ b ^ x ^ y) & ~((a & x) ^ (b & y))


def permitted_mask(phases, acts, hit, full):
    increase = phases & ~(phases << 1) & ~1
    decrease = (phases << 1) & ~phases & full
    if not increase or not decrease:
        return 0
    both_seen = max(increase & -increase, decrease & -decrease)
    return increase & -both_seen & ~((acts | hit) << 1)


def predict_cost(slots, address, acts, hit):
    result = 0
    for tick in positions(slots):
        used = address & (tick-1)
        direct, paid = used & ~acts, used & acts
        n = direct.bit_count()
        if not n:
            continue
        high = (direct & hit).bit_count()
        m = paid.bit_count()
        if m:
            yes = 3*high*m > n*(m+3*(paid & hit).bit_count())
        else:
            yes = 3*high > n
        if yes:
            result |= tick
    return result


def predicted_mask(arm, phases, holds, hit, full):
    after_two = full & ~3
    if arm in ("now", "erase"):
        return 0
    if arm == "fixed":
        return after_two
    if arm == "blind":
        return predict_cost(after_two, after_two, holds, hit)
    opportunities = permitted_mask(phases, holds, hit, full)
    if arm == "gate":
        return opportunities
    if arm in ("wrongB", "B"):
        index = opportunities if arm == "B" else after_two ^ opportunities
        return predict_cost(opportunities, index, holds, hit)
    if arm in ("R1", "R3"):
        # The latest actual immediate receipt determines all remaining credit.
        direct = opportunities & ~holds
        chosen = 0
        for tick in positions(opportunities):
            past = direct & (tick-1)
            if not past:
                continue
            last = 1 << (past.bit_length()-1)
            since = opportunities & (tick-1) & ~(2*last-1)
            if last & hit and since.bit_count() < int(arm[-1]):
                chosen |= tick
        return chosen
    raise ValueError(arm)


def rotate_mask(slots, holds):
    if not holds:
        return 0
    require(holds & ~slots == 0, "not eligible")
    result = 0
    for t in positions(holds):
        following = (slots & ~(2*t-1)) or slots
        result |= following & -following
    return result


def count_power(hit, old, x, y):
    h, f = hit.bit_count(), old.bit_count()
    savings = [3*(f-h)-mask.bit_count() for mask in (x, y)]
    worst = max(6 if mask & hit else 5 if hit else 3 if mask else 2 for mask in (x, y))
    tail_up = worst > (5 if old else 2)
    ok = min(savings) > 0 and not tail_up and h <= f
    harmed = min(savings) < 0 or tail_up or h > f
    avoided = old & ~hit
    saved = 6*avoided.bit_count() - sum((mask & avoided).bit_count() for mask in (x, y))
    net, wait = sum(savings), x | y
    stats = dict(worlds=1, joint=ok, clean=net == saved, clean_joint=ok and net == saved,
                 hurt=harmed, shift=net == 0 and min(savings) < 0, net_down=net > 0,
                 net_down_failed=net > 0 and not ok, saved=saved, lost=saved-net,
                 late_delta=2*(h-f), tail_up=tail_up, active=bool(wait), different=x != y,
                 effect=bool(wait), gain=bool(avoided), first_win=bool(avoided & (wait & -wait)),
                 none=not wait)
    return stats, savings


def reconstruct_classes(tails, expected):
    for cohort, histories in tails.items():
        final = defaultdict(list)
        prefixes = [defaultdict(lambda: [0, 0]) for _ in range(12)]
        for own, hits, code, result in histories:
            final[own, hits].append((code, result))
            for j in range(12):
                before = (1 << (5 + 2*j)) - 1
                prefixes[j][own & before, hits & before][int(code[j])] += 1
        hist = Counter()
        mixed = 0
        for (own, hits), group in final.items():
            known = [i for i in range(12) if not (own >> (5+2*i)) & 1]
            hist[str(len(known))] += 1
            require(len(group) == 1 << (12-len(known)), "local class size")
            require(len({tuple(word[i] for i in known) for word, _ in group}) == 1,
                    "direct evidence")
            mixed += len({v for _, v in group}) > 1
        for block in prefixes:
            require(all(a == b for a, b in block.values()), "prefix balance")
        summary = dict(classes=len(final), direct=dict(hist), mixed_joint_classes=mixed,
                       wrong_size=0, ambiguous_direct_bits=0,
                       prefix_classes=list(map(len, prefixes)), best_correct=[2048]*12)
        arm = cohort.split("_")[1]
        if arm == "B":
            require(len(final) == 1, "constant-return class")
        else:
            cap = int(arm[-1])
            free = [1]
            for length in range(1, 13):
                free.append(free[-1] + free[max(0, length-1-cap)])
            require(len(final) == free[12-cap], "branch count")
        require(mixed == len(final), "unseen alternatives to every outcome")
        require(summary == expected[cohort], "class summary")
    require(set(tails) == set(expected), "cohorts")


def check_boundary():
    # Work only from integers of phase bits, independent of the simulation loop.
    primary = ("B", "R1", "R3")
    arms = ("now", "fixed", "erase", "blind", "wrongB", "gate", *primary,
            "shiftB", "slotB", "shiftR1", "slotR1", "shiftR3", "slotR3")
    targets = {("tail"+str(d), z) for d in range(2) for z in strings(12)}
    targets.update(("cycle"+str(n), code) for n in range(1, 7) for code in strings(2*n))
    data = get("boundary.json")
    totals = defaultdict(lambda: defaultdict(Counter))
    samples, tails = {}, defaultdict(list)
    for row in records("partitions.csv"):
        family, word = row.pop("family"), row.pop("code")
        targets.remove((family, word))
        tail = family.startswith("tail")
        if tail:
            d = int(family[-1])
            u = "01"*14
            v = "1111" + "".join("11" if int(z) else "10" for z in word)
            if d:
                u, v = v, u
        else:
            h = len(word)//2
            u, v = word[:h]*6, word[h:]*6
        n = len(u)
        full = (1 << n)-1
        a, b = bits(u), bits(v)
        old = ~(a ^ b) & full
        previous = {}
        for arm in arms:
            x, y = (int(row.pop(arm+"_"+key), 16) for key in "xy")
            hit = power_masks(a, b, x, y, full)
            for idx, (phases, holds) in enumerate(((a, x), (b, y))):
                if arm.startswith(("slot", "shift")):
                    sx, sy, contact = previous[arm[4:] if arm.startswith("slot") else arm[5:]]
                    taken = (sx, sy)[idx]
                    allowed = (permitted_mask(phases, taken, contact, full)
                               if arm.startswith("slot") else full & ~3)
                    want = rotate_mask(allowed, taken)
                else:
                    want = predicted_mask(arm, phases, holds, hit, full)
                require(want == holds, ("masked actions", family, word, arm, idx, want, holds))
            metrics, saved = count_power(hit, old, x, y)
            totals[family][arm].update(metrics)
            if arm not in primary:
                continue
            previous[arm] = x, y, hit
            require(not (x & y or hit & ~old or metrics["tail_up"] or metrics["late_delta"] > 0),
                    "protected start bound")
            chosen = None
            if tail:
                require(not (x, y)[1-d], "unexpected waiting peer")
                tails[f"{d}_{arm}"].append(((x, y)[d], hit, word, metrics["joint"]))
                if arm == "B":
                    amount = 3*word.count("1")
                    require(saved[d] == amount-12 and saved[1-d] == amount, "tail identity")
                if d == 0 and len(set(word)) == 1:
                    chosen = "tail_"+word[0]+"_"+arm
            else:
                if metrics["hurt"] and "first_harm_"+arm not in samples:
                    chosen = "first_harm_"+arm
                if word == "010101101110":
                    actions = [action_list(t, n) for t in (x, y)]
                    samples["prediction_"+arm] = dict(
                        actions=actions, elapsed=physical("power", [timeline(u)[:n], timeline(v)[:n]], actions),
                        base=physical("power", [timeline(u)[:n], timeline(v)[:n]], [[0]*n]*2), saved=saved)
            if chosen:
                actions = [action_list(t, n) for t in (x, y)]
                times = [timeline(u)[:n], timeline(v)[:n]]
                sample = dict(actions=actions, elapsed=physical("power", times, actions),
                              base=physical("power", times, [[0]*n]*2), saved=saved)
                if not tail:
                    sample.update(size=family, calendars=word)
                samples[chosen] = sample
        require(not row, "extra arms")
    require(not targets and samples == data["examples"], "third study/selected counterexamples")
    require(dict(totals) == data["totals"], "independent mask totals")
    require(data["exceptions"] == dict(peer_waits=0, wrong_savings=0), "tail exceptions")
    reconstruct_classes(tails, data["partitions"])


def audit():
    check_forks()
    check_logs("dev.csv", "dev_totals.csv", (3,))
    print("Reconstructed local decisions and 512 indistinguishable pairs.", flush=True)
    tapes = check_logs("decisions.csv", "held.csv", (4, 5), EXTRA)
    audit_power()
    audit_transplants(tapes)
    print("Reconstructed 53760 decision rows and 15360 transplant rows.", flush=True)
    check_boundary()
    print("Reconstructed 13652 histories across 15 arms, costs and equivalence classes.", flush=True)


if __name__ == "__main__":
    audit()
