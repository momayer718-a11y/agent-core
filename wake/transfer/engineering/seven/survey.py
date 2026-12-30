"""Primary windows, event-level counterfactual labels and strict return tests."""

from collections import Counter, defaultdict
import csv
from io import StringIO

from yard import BEFORE, COST, ROUTES, designs, learned, phase, schedule, strategies, tag


def csv_bytes(rows):
    target = StringIO()
    csv.writer(target, lineterminator="\n").writerows(rows)
    return target.getvalue().encode("ascii")


def table(counts, fields):
    columns = list(next(iter(counts.values())))
    rows = [[*fields, *columns]]
    for item, values in sorted(counts.items()):
        rows.append([*item, *(int(values[k]) for k in columns)])
    return csv_bytes(rows)


def identify(calendar, route, data, choices):
    """Scan the whole evaluation window. No outside neighbors close a run."""
    stop = len(data)
    start = stop - (stop-6)//3
    regular = [i for i in range(start, stop) if not calendar.short[i]]
    events = {i for i in range(start, stop) if not data[i] & 64}
    if not events.issubset(regular):
        raise ValueError("short job modified")
    single = [i for i in regular if i in events and start < i < stop-1 and
              not (i-1 in events or i+1 in events)]
    at_edge = sum(i in events for i in (start, stop-1))
    series = sum(i in events and i-1 not in events and i+1 in events for i in regular)
    ideal = set()
    same = set()
    erase = set()
    shift = set()
    unseen = set()
    family = Counter()
    for i in regular:
        both = phase(route, calendar.dates[i])
        left = BEFORE[data[i]]
        pay = COST[route]
        old, new = pay[both[4+left]], pay[both[left]]
        if new[0] < old[0] and new[1] <= old[1]:
            ideal.add(i)
        if new[:2] == old[:2]:
            same.add(i)
        vote = choices[i]
        if bool(vote & 1) != (i in events):
            raise ValueError("prediction was not enacted")
        family[(vote >> 3) & 15] += 1
        if vote & 128:
            unseen.add(i)
        if vote & 2:
            erase.add(i)
        if vote & 4:
            shift.add(i)

    reused = changed = left_context = missing_return = 0
    for i in single:
        if calendar.short[i+1] or calendar.cue[i+1] == calendar.cue[i]:
            continue
        left_context += 1
        j = next((n for n in regular if n > i+1 and calendar.cue[n] == calendar.cue[i]), None)
        if j is None:
            missing_return += 1
        elif j in events:
            reused += 1
            changed += i not in erase or i not in shift
    values = dict(n=1, regular=len(regular), suitable=len(ideal),
                  without_suitable=not ideal, keep_only=not events, released=len(events),
                  proper=len(events & ideal), wrong=len(events-ideal),
                  wrong_tie=len(events & same), missed=len(ideal-events),
                  no_example=len(unseen), novel_release=len(events & unseen),
                  novel_error=len((events & unseen)-ideal),
                  single=len(single), single_good=len(ideal.intersection(single)),
                  with_single=bool(single), continuous_runs=series, on_edge=at_edge,
                  ends_changed=stop-1 in events, adjacent_or_edge=len(events)-len(single),
                  exit_context=left_context, no_return=missing_return, reused=reused,
                  history_reuse=changed, with_history_reuse=bool(changed),
                  delete_flip=len(events ^ erase), rotate_flip=len(events ^ shift),
                  lose_delete=len(events-erase), lose_rotate=len(events-shift),
                  drop_all_flip=len(events), empty_model=family[1], u_only=family[2],
                  v_only=family[4], either=family[6], joint=family[8],
                  echo=sum(bool(code & 16) for code in data[start:]))
    if sum(family.values()) != sum(family[i] for i in (1, 2, 4, 6, 8)):
        raise ValueError("unexpected projection")
    return values, single


def bill(clock, route, old, new, lo, hi):
    lookup = COST[route]
    before = [lookup[r] for r in old[lo:hi]]
    after = [lookup[r] for r in new[lo:hi]]
    result = []
    for i, (a, b) in enumerate(zip(zip(*before), zip(*after))):
        if not i:
            prep = clock.prep[lo:hi]
            a = [u+p for u, p in zip(a, prep)]
            b = [u+p for u, p in zip(b, prep)]
        delta = [v-u for u, v in zip(a, b)]
        result.append((sum(a), sum(b), max(a), max(b),
                       sum(x < 0 for x in delta), delta.count(0), sum(x > 0 for x in delta)))
    return result


class Bills:
    def __init__(self):
        self.rows = defaultdict(Counter)

    def add(self, clock, route, label, old, new, lo, hi):
        result = bill(clock, route, old, new, lo, hi)
        for party, (u, v, a, b, f, e, s) in zip("ABCD", result):
            self.rows[route, label, party].update(
                n=1, base=u, trial=v, delta=v-u, base_peak_sum=a, trial_peak_sum=b,
                up=v > u, down=v < u, same=v == u, worse_peak=b > a,
                better_peak=b < a, any_slower=s > 0, faster=f, equal=e, slower=s)
        return result

    def export(self):
        return table(self.rows, ["route", "comparison", "party"])


def score(bills, clock, route, traces, mode):
    stop = len(clock.dates)
    start = stop-(stop-6)//3
    x = traces[mode]
    k = traces["K"]
    result = {}
    if mode == "X":
        warm = bills.add(clock, route, "old_K-I", traces["I"], k, 0, 6)
        result.update(old_totals=all(v < u for u, v, *_ in warm[:2]),
                      old_gain=all(v < u and b <= a for u, v, a, b, *_ in warm[:2]))
        for name, lo, hi in (("old", 0, 6), ("learn", 6, start), ("test", start, stop)):
            bills.add(clock, route, name+"_K-R", traces["R"], k, lo, hi)
    bills.add(clock, route, "learn_"+mode+"-K", k, x, 6, start)
    for arm in "KNP":
        pair = bills.add(clock, route, "test_"+mode+"-"+arm, traces[arm], x, start, stop)
        if arm == "K":
            result.update(upstream=pair[0][1] < pair[0][0] and not (pair[0][-1] or pair[1][-1]),
                          tail_job=bool(pair[2][-1] or pair[3][-1]),
                          hidden_job=pair[0][1] < pair[0][0] and
                          not (pair[0][-1] or pair[1][-1]) and bool(pair[2][-1] or pair[3][-1]),
                          net_up=sum(v-u for u, v, *_ in pair) > 0)
    return result


def initial(length):
    summary = defaultdict(Counter)
    bills = Bills()
    by_b = defaultdict(list)
    header = ["case", "route", "I", "K", "N", "R", "X", "P", "votes",
              "first", "strict", "proper", "wrong", "missed", "reuse"]
    for key in designs(length):
        original, normal = schedule(key), schedule(key, True)
        policy = None
        for route in ROUTES:
            runs = {m: strategies(original, route, m) for m in "IKN"}
            runs["R"] = strategies(normal, route, "K")
            runs["X"], advice, trigger = learned(original, route)
            runs["P"] = strategies(original, route, "P", trigger)
            actions = bytes(x >> 6 for x in runs["X"])
            if policy is not None and actions != policy:
                raise ValueError("route changed first policy")
            policy = actions
            if route == "C0" and any(x & 16 for data in runs.values() for x in data):
                raise ValueError("unexpected C0 echo")
            metrics, singles = identify(original, route, runs["X"], advice)
            metrics.update(score(bills, original, route, runs, "X"))
            summary[route, "all"].update(metrics)
            summary[route, "shift"+str(key.s)].update(metrics)
            summary[route, "b"+key.b].update(metrics)
            by_b[key.b].append([tag(key), route, *(runs[m].hex() for m in "IKNRXP"),
                                advice.hex(), singles[0] if singles else "", len(singles),
                                *(metrics[f] for f in ("proper", "wrong", "missed", "history_reuse"))])
    files = {"first.csv": table(summary, ["route", "scope"]), "x_bills.csv": bills.export()}
    for b, rows in by_b.items():
        files["x_"+b+".csv"] = csv_bytes([header, *rows])
    return files


def save(data, prefix):
    from pathlib import Path
    for name, content in data.items():
        if len(content) >= 4_000_000:
            raise ValueError(name)
        with Path(prefix+"_"+name).open("xb") as out:
            out.write(content)


if __name__ == "__main__":
    save(initial(3), "dev")
