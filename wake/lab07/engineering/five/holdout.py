"""Frozen comparison. Only after both observers and the scorer were registered."""

from collections import Counter, defaultdict
from itertools import product
import json

from contrast import interval, pooled
from field import Scene, check, decode
from series import WORLDS, pretty, save, study


VERSIONS = {"held_pool": pooled, "held_gap": interval}


def population():
    for a, b, c in product(range(16), range(16), (3, 5)):
        for s, j in [(-1, -1), *product(range(2), (4, 7))]:
            yield Scene(24, a, b, c, s, j), None


def categories(scene):
    meetings = sum(scene.arrival(0, i) == scene.arrival(1, i) for i in range(scene.n))
    names = ["all", "meet_" + str(meetings), "shock" if scene.side != -1 else "quiet"]
    if meetings not in (0, scene.n):
        names.append("partial")
        if scene.side == -1:
            names.append("quiet_partial")
    if scene.a == scene.b and scene.side == -1:
        names.append("twins")
    return names


def labels_for(row, world, by_gap, histories):
    scene = Scene(*row["scene"])
    rows = decode(scene, world, row["actions"])
    c = Counter()
    times = (Counter(), Counter(), Counter())
    for s in range(2):
        tried = set()
        past = bytearray()
        for i, (a, t, b, f) in enumerate(rows[s]):
            own = t - a
            if i:
                period = times[i // 8]
                peer = rows[1 - s][i]
                group = a - rows[s][i-1][0] if by_gap else 0
                attempt = "repeat" if group in tried else "probe"
                # Defer only pays for this item on a common arrival with an immediate peer.
                want = int(world == "press" and a == peer[0] == peer[1])
                key = (a, bytes(past))
                bucket = histories.setdefault(key, [own, 0, 0])
                check(bucket[0] == own, "different decisions with identical local data")
                bucket[1 + want] += 1
                for counts in (c, period):
                    counts["decisions"] += 1
                    counts["prefer_wait"] += want
                    counts["missed"] += want and not own
                    counts["immediate_right"] += not want and not own
                    counts["waits"] += own
                    counts["right_waits"] += want and own
                    counts["wrong_waits"] += not want and own
                    counts["errors"] += want != own
                    if own:
                        counts[attempt] += 1
                        counts[attempt + "_help"] += want
                        counts[attempt + "_harm"] += not want
                if own:
                    tried.add(group)
            # Previous arrival recovered as 12*i + offset. One byte is lossless.
            offset = a - 12 * i
            check(offset in (0, 3) and 2 <= f - a <= 9, "receipt range")
            past.append((offset << 5) | (own << 4) | (f - a))
    c["runs"] = 1
    c["joint"] = row["joint"]
    c["hurt"] = row["hurt"]
    c["common_wins"] = row["shift"][0].bit_count()
    c["independent_wins"] = row["shift"][1]
    c["any_probe"] = int(bool(c["probe"]))
    c["any_repeat"] = int(bool(c["repeat"]))
    c["any_failed_repeat"] = int(bool(c["repeat_harm"]))
    c["any_good_repeat"] = int(bool(c["repeat_help"]))
    c["good_and_bad_wait"] = int(bool(c["right_waits"] and c["wrong_waits"]))
    c["natural_only_pairs"] = row["joint"] * (scene.n - 1 - c["common_wins"])
    c["shift_only_pairs"] = (1 - row["joint"]) * c["common_wins"]
    return c, times


def history_bound(histories):
    c = Counter()
    for action, now, wait in histories.values():
        c["groups"] += 1
        c["decisions"] += now + wait
        c["conflict_groups"] += min(now, wait) > 0
        c["conflict_points"] += (now + wait) if now and wait else 0
        c["lower_bound"] += min(now, wait)
        c["actual_errors"] += now if action else wait
        c["always_now_errors"] += wait
    check(c["decisions"] == 2560 * 2 * 23, "decision count")
    return c


def inspect(files):
    result = {}
    for world in WORLDS:
        keys = [v + "_" + world for v in VERSIONS]
        rows = [[json.loads(x) for x in files[k + ".jsonl"].splitlines()] for k in keys]
        pairs = defaultdict(Counter)
        for index, k in enumerate(keys):
            histories = {}
            strata = defaultdict(Counter)
            periods = (Counter(), Counter(), Counter())
            for row in rows[index]:
                counts, times = labels_for(row, world, index == 1, histories)
                for name in categories(Scene(*row["scene"])):
                    strata[name].update(counts)
                for aggregate, band in zip(periods, times):
                    aggregate.update(band)
            raw = json.loads(files[list(VERSIONS)[index] + ".json"])[world]
            main = raw["arms"]["main"]
            all_rows = strata["all"]
            check(all_rows["right_waits"] == main["helpful_waits"]
                  and all_rows["wrong_waits"] == main["costly_waits"]
                  and all_rows["missed"] == main["missed_solo"]
                  and all_rows["joint"] == main["joint"]
                  and strata["quiet_partial"]["runs"] == 448, "cross totals")
            table = history_bound(histories)
            check(table["actual_errors"] == all_rows["errors"], "choice loss")
            result[k] = dict(history=table, strata=strata, periods=periods)
            del histories
        for lhs, rhs in zip(*rows, strict=True):
            check(lhs["scene"] == rhs["scene"] and lhs["baseline"] == rhs["baseline"],
                  "paired comparison")
            for name in categories(Scene(*lhs["scene"])):
                count = pairs[name]
                count["scenes"] += 1
                count["pool_only"] += lhs["joint"] and not rhs["joint"]
                count["gap_only"] += rhs["joint"] and not lhs["joint"]
                count["both"] += lhs["joint"] and rhs["joint"]
                count["neither"] += not lhs["joint"] and not rhs["joint"]
                count["same_actions"] += lhs["actions"] == rhs["actions"]
                count["gap_hurt_only"] += rhs["hurt"] and not lhs["hurt"]
                count["pool_hurt_only"] += lhs["hurt"] and not rhs["hurt"]
        result["paired_" + world] = pairs
    return result


def holdout():
    files = {}
    for label, build in VERSIONS.items():
        files.update(study(label, population(), build, 2560))
    files["held_comparison.json"] = pretty(inspect(files))
    return files


if __name__ == "__main__":
    save(holdout())
