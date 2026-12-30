"""Reconstruct the one-batch delay comparison from clocks and physical laws."""

from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json

import audit as ref

D = range(1, 25)
F = ("runs fewer_rounds fewer_runs before5_changes chosen wrong_run earlier later "
     "new_select dense_dirty dense_hit dirty hit wrong gain loss zero lead held cost "
     "saved missed both_free both_still relative_free").split()


@lru_cache(maxsize=32768)
def channel(signal, col, shift, held):
    return tuple((t, col, t+shift, int(b), 4 if held and t == 1 else t+1)
                 for t, b in enumerate("0"+signal))


def sources(w, off, code):
    return tuple(channel(w[k], c, ref.CLOCKS[off][c], bool(code & (1 << c)))
                 for c, k in enumerate("ABMY"))


def clock_checks(channels, cut, lane):
    """Enumerate all four clocks consistent with the cut AND chosen gate."""
    support = []
    for readings in channels:
        known = [(stamp, bit, seen) for _, _, stamp, bit, seen in readings if seen < cut]
        maps = {}
        for shift in (-1, 0, 1):
            if all(seen-3 <= stamp-shift <= seen for stamp, bit, seen in known):
                maps[shift] = {stamp-shift: bit for stamp, bit, seen in known}
        assert maps
        support.append(maps)
    remain = []
    for vector in product(*support):
        x, y = (support[j][vector[j]] for j in (lane, 3))
        if all(x[t] == y[t] for t in x.keys() & y.keys()):
            remain.append(vector)
    assert remain
    return (len(support[0]) > 1 and len(support[1]) > 1,
            all(len({v[i] for v in remain}) > 1 for i in (0, 1)),
            len({v[3]-v[lane] for v in remain}) > 1)


def old_check(stage, machine, worlds, expected):
    marks = ref.read(stage+"_"+machine+"_marks")
    for profile in ref.PROFILES:
        values = Counter()
        for row in marks:
            w = worlds[int(row["world"])]
            if row["profile"] != profile or w["gate"] not in ("A", "B"):
                continue
            text = row["local"]
            c = min((t for t in D if text[t-1] in ("1", "2")), default=25)
            if c > 24:
                continue
            values["runs_chosen"] += 1
            channels = ref.observe(w, profile, int(row["offset"]))
            raw, still, rel = clock_checks(channels, c, int(w["gate"] == "B"))
            for t in error_dates(w)[1]:
                if t >= c:
                    values.update(hit=1, both_free=raw, both_still=still, relative_free=rel)
        expected[stage, machine, profile] = values


def replay(stage, machine, worlds, rows, log):
    loc = 0
    state = bytes(32)

    def emit(t, tag, data):
        nonlocal loc, state
        line = json.dumps([t, tag, data], separators=(",", ":"), sort_keys=True).encode("ascii")
        state = sha256(state+line).digest()
        assert log[loc] == dict(stage=stage, machine=machine, round=str(t), phase=tag,
                                bytes=str(len(line)), digest=state.hex())
        loc += 1

    assert len(rows) == 21504
    emit(0, "freeze", [ref.objects(stage+"_old")[machine], len(rows)])
    per_slot = []
    for i, row in enumerate(rows):
        world, sub = divmod(i, 48)
        off, mask = divmod(sub, 16)
        assert [int(row[k]) for k in ("slot", "world", "offset", "mask")] == [
            i, world, off, mask]
        w = worlds[world]
        signals = sources(w, off, mask)
        for mode in ("literal", "local", "known"):
            assert row[mode] == ref.candidates(signals, mode), (stage, machine, i, mode)
        assert ref.domains(signals) == row["at1"]+row["at2"]*3+row["at5"]*20
        # Check every edge of the inclusion order on changed channels.
        for col in range(4):
            if mask & (1 << col):
                less = rows[i-(1 << col)]
                for key in ("literal", "known"):
                    assert row[key][4:] == less[key][4:]
                assert all(ref.CODES.index(x) | ref.CODES.index(y) == ref.CODES.index(y)
                           for x, y in zip(row["local"][4:], less["local"][4:], strict=True))
        if w["gate"] in ("A", "B"):
            shadow = rows[i+5*48]
            assert worlds[world+5]["gate"] == "twin"+w["gate"]
            assert all(row[k] == shadow[k] for k in row if k not in ("world", "slot"))
        if mask:
            original = sources(w, off, 0)
            for current, base in zip(signals, original, strict=True):
                for changed, old in zip(current, base, strict=True):
                    assert changed[:4] == old[:4] and changed[4] >= old[4]
                    if changed[4] != old[4]:
                        assert (old[0], old[3], old[4], changed[4]) == (1, 1, 2, 4)
        per_slot.append((signals, ref.basic(signals, 0), ref.basic(signals, 1)))

    # Dictionary of arrivals built in channel order, then sorted by time and column.
    batches = defaultdict(dict)
    for sig, last, most in per_slot:
        for s in sig:
            if s not in batches:
                index = defaultdict(list)
                for t, col, local, bit, seen in s:
                    index[seen].append((t, col, local+100, bit))
                batches[s] = index
    for t in D:
        packets, picks, known = [], [], []
        for row, (signals, last, most) in zip(rows, per_slot, strict=True):
            batch = sorted(x for s in signals for x in batches[s].get(t-1, ()))
            packets.append([x[1:] for x in batch])
            d = row["at1" if t == 1 else "at2" if t <= 4 else "at5"]
            picks.append([ref.CODES.index(row["local"][t-1]), ref.CODES.index(row["literal"][t-1]),
                          int(d[::-1], 8), int(last[t-1]), int(most[t-1])])
            known.append(ref.CODES.index(row["known"][t-1]))
        emit(t, "before", [dict(before=t, batches=packets), picks, known])
        emit(t, "reveal", [t % 4, [[int(w[k][t-1]) for k in "ABMY"] for w in worlds]])
    assert loc == len(log) == 49


def error_dates(w):
    all_errors = {t for t in D if w["Y"][t-1] != w["M"][t-1]}
    first = [min((t for t in all_errors if t % 4 == j), default=0) for j in range(4)]
    return all_errors, first


def dates(r):
    return {i for i in D if r["local"][i-1] in ("1", "2")}


def recount(w, group, result):
    baseline = group[0]
    before = dates(baseline)
    c0 = min(before | {25})
    errors, first = error_dates(w)
    u = min(errors, default=0)
    single = w["gate"] in ("A", "B")
    gains = []
    starts = []
    for mask, row in enumerate(group):
        picks = dates(row)
        c = min(picks | {25})
        starts.append(c)
        assert picks == set(range(c, 25))
        assert c > u and c >= 5
        if single:
            assert all(row["local"][t-1] == ("1" if w["gate"] == "A" else "2") for t in picks)
        else:
            assert not picks or w["gate"].startswith("twin")
        good = picks if single else set()
        hits = set(first) & good
        added = hits-before
        gains.append(sum(1 << (t % 4) for t in added))
        later_cuts = {t for t in D if row["local"][t-1] != baseline["local"][t-1]}
        after = later_cuts-set(range(1, 5))
        score = result[mask]
        score.update(runs=1, fewer_rounds=len(after), fewer_runs=bool(after),
                     before5_changes=len(later_cuts-after), chosen=bool(picks),
                     wrong_run=bool(picks-good), earlier=c < c0, later=c > c0, new_select=c0 == 25 > c,
                     dense_dirty=bool(u), dense_hit=u in good, dirty=sum(t > 0 for t in first),
                     hit=len(hits), wrong=len((picks-good).intersection(first)),
                     gain=len(added), loss=len(before.intersection(first)-good) if single else 0,
                     zero=c in hits, lead=sum(t-c for t in hits),
                     held=len(picks), cost=len(picks-errors), saved=len(good & errors),
                     missed=len(errors-good))
        if hits:
            off = int(row["offset"])
            flags = clock_checks(sources(w, off, mask), c, int(w["gate"] == "B"))
            for item, valid in zip(("both_free", "both_still", "relative_free"), flags, strict=True):
                score[item] += len(hits)*valid
    return starts, gains


def smallest(predicate):
    for count in range(1, 5):
        masks = [str(i) for i in range(1, 16) if bin(i).count("1") == count and predicate(i)]
        if masks:
            return ".".join(masks)
    return "-"


def run():
    if not __debug__:
        raise RuntimeError("enable assertions")
    scores, clock_summary = {}, {}
    lookup = {}
    examples = defaultdict(dict)
    log = ref.read("pulse_log")
    assert len(log) == 196
    for stage, machine in product(("dev", "test"), ("queue", "cool")):
        label = stage+"_"+machine
        worlds = list(ref.physical(stage, machine))
        data = ref.read("pulse_"+label)
        old_check(stage, machine, worlds, clock_summary)
        replay(stage, machine, worlds, data, [row for row in log if row["stage"] == stage
                                             and row["machine"] == machine])
        for w in worlds:
            i = int(w["world"])
            for offset in range(3):
                start = 48*i+16*offset
                counters = [scores.setdefault((stage, machine, w["gate"], str(m)), Counter())
                            for m in range(16)]
                c, gain = recount(w, data[start:start+16], counters)
                if w["gate"] not in ("A", "B") or c[0] == c[-1]:
                    continue
                assert c[-1] == min(c)
                early = smallest(lambda m: c[m] < c[0])
                match = smallest(lambda m: c[m] == min(c))
                phases = [smallest(lambda m: (gain[m] >> j) % 2) for j in range(4)]
                lookup[stage, machine, str(i), str(offset)] = [str(x) for x in (
                    c[0], c[-1], gain[-1], early, match, *phases)]
                ex = dict(world=i, offset=offset, gate=w["gate"], start=c, gained_bits=gain,
                          U=int(w["U"]), min_earlier=early, min_equal=match, by_phase=phases)
                examples[label].setdefault("earlier", ex)
                if gain[-1]:
                    examples[label].setdefault("hit_gain", ex)
                if c[0] == 25:
                    examples[label].setdefault("new_pick", ex)
                if set(match.split(".")).isdisjoint({"1", "2", "4", "8"}):
                    examples[label].setdefault("multi", ex)
        for fun in (ref.models, ref.deadline, ref.positives, ref.stream, channel):
            fun.cache_clear()
    assert examples == ref.objects("pulse_examples")
    for row in ref.read("pulse_minima"):
        k = tuple(row.pop(name) for name in ("stage", "machine", "world", "offset"))
        assert list(row.values()) == lookup.pop(k)
    assert not lookup
    for name, grouping, fields, counts in (
            ("pulse_scores", ("stage", "machine", "gate", "mask"), F, scores),
            ("conditional", ("stage", "machine", "profile"),
             "runs_chosen hit both_free both_still relative_free".split(), clock_summary)):
        for row in ref.read(name):
            k = tuple(row.pop(name) for name in grouping)
            expected = counts.pop(k)
            assert row == {key: str(expected[key]) for key in fields}, (k, row, expected)
        assert not counts


if __name__ == "__main__":
    run()
    print("all pulse decisions, clock sets, ledger entries and paired costs checked")
