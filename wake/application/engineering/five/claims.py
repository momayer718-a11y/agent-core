"""Bind the reported counts and selected counterexamples to the frozen calculations."""

from collections import Counter

import reference as ref

T = ref.TEST


def take(row, keys, *values):
    ref.same([row[x] for x in keys.split()], list(values))


def compare(rows, name, *values):
    take(rows[name], "joint itemwise_joint harmed shift sum_lower net slowed_items", *values)


def controls(rows, name, paired, clean):
    methods = ["fixed"]+[name+"_"+t for t in ("erase", "mismatch", "rotate", "replace")]
    T.assertEqual([rows[t]["joint"] for t in methods], paired)
    T.assertEqual([rows[t]["itemwise_joint"] for t in methods], clean)


def metrics(block, name, totals):
    ref.same(ref.metrics(ref.decode(block["arms"][name])), totals)


def total(block, label):
    return [m[0] for m in ref.metrics(ref.decode(block["arms"][label]))]


def joint(row, name):
    a = row["arms"]
    return ref.wins(*(ref.metrics(ref.decode(a[k])) for k in ("now", name)))


def shifts(records, scores, label, expected):
    times = [row[label] for row in scores["timing"]]
    for i, count in enumerate(expected):
        window = [t for t, rec in zip(times, records) if rec["case"][0] == ("later", "inline", "queue")[i]]
        expected_columns = count if isinstance(count, list) else [count]*4
        ref.same([sum(s[col] is not None for s in window) for col in range(4)], expected_columns)


def development(records, scores):
    for label, net, joint_count, harm, shift, lower, calls in (
            ("later", 206, 20, 80, 8, 88, 490),
            ("inline", -72, 0, 104, 72, 0, 490),
            ("queue", -72, 0, 104, 72, 0, 0)):
        compare(scores["scores"][label], "recent", joint_count, 0, harm, shift, lower, net, 368)
        take(scores["work"][label]["now"], "ties", 768)
        take(scores["work"][label]["recent"], "outside ties retries", 350, 490, calls)
    shifts(records, scores, "recent", [112, 112, 112])
    controls(scores["scores"]["later"], "recent", [0, 0, 8, 4, 8], [0]*5)
    receipt = scores["receipts"]["later"]["recent"]
    take(receipt["trial_late"], "missing impossible open false_joint", 256, 96, 32, 12)
    take(receipt["base_late"], "hidden_joint", 20)
    take(receipt["both_late"], "false_joint hidden_joint", 8, 20)
    ref.same([total(records[18], t) for t in ("now", "recent", "recent_replace")],
             [[24, 24], [23, 20], [19, 25]])
    ref.same(scores["timing"][18]["recent"], [32, 33, 32, 33])
    metrics(records[22], "recent", [[17, 3, 2], [20, 3, 3]])


def holdout(records, stats, forks):
    rows = stats["scores"]["later"]
    compare(rows, "recent", 32, 24, 176, 16, 96, -222, 922)
    compare(rows, "double", 72, 72, 120, 0, 128, 112, 480)
    compare(rows, "reserve", 48, 24, 112, 0, 160, 672, 958)
    compare(rows, "contrast", 72, 72, 72, 0, 200, 888, 480)
    take(rows["contrast"], "left_saved right_saved some_slower", 444, 444, 120)
    controls(rows, "contrast", [0, 0, 8, 50, 80], [0, 0, 8, 0, 72])
    take(rows["contrast_vs_contrast_rotate"], "joint harmed", 82, 78)
    take(rows["contrast_vs_contrast_replace"], "joint", 0)
    take(stats["work"]["later"]["contrast"], "outside ties queue", 1848, 936, 1872)
    take(stats["work"]["later"]["now"], "ties queue", 2304, 4608)
    take(stats["receipts"]["later"]["contrast"]["trial_late"], "impossible open false_joint", 190, 98, 26)
    for device in ("inline", "queue"):
        for label, net in (("reserve", 0), ("contrast", 0), ("recent", -772), ("double", -480)):
            take(stats["scores"][device][label], "joint net sum_lower", 0, net, 0)
    shifts(records, stats, "contrast", [240, 0, 0])
    shifts(records, stats, "recent", [240, [240, 184, 240, 168], [240, 184, 240, 168]])
    shifts(records, stats, "double", [240, [240, 120, 240, 104], [240, 120, 240, 104]])
    ref.same(stats["timing"][288]["recent"], [25, None, 25, None])
    for i in (288, 576):
        baseline = records[i]["arms"]["now"]
        changed = records[i]["arms"]["recent"]
        T.assertNotEqual(changed[:2], baseline[:2])
        ref.same(ref.decode(baseline), ref.decode(changed))
    different = {i for i, r in enumerate(records[:288]) if r["case"][1] != r["case"][2]}
    wins = {method: {i for i, r in enumerate(records[:288]) if joint(r, method)}
            for method in ("recent", "contrast", "double")}
    T.assertEqual(wins["contrast"], wins["double"])
    T.assertEqual(len(different), 240)
    T.assertEqual(len(different.intersection(wins["contrast"])), 32)
    T.assertFalse(different.intersection(wins["recent"]))
    ref.same(stats["timing"][10]["contrast"], [49, 51, 49, 51])
    ref.same([total(records[10], t) for t in ("now", "contrast", "contrast_replace",
             "contrast_rotate", "contrast_mismatch")], [[24, 24], [21, 22], [22, 22], [27, 26], [37, 36]])
    metrics(records[4], "contrast", [[21, 3, 1], [33, 4, 7]])
    ref.same([total(records[30], t) for t in ("now", "contrast", "contrast_replace")],
             [[32, 32], [32, 20], [26, 27]])
    for i, row in enumerate(forks):
        actor = row["local"]
        ends = [ref.decode(t)[actor][-1] for t in row["trials"]]
        T.assertEqual(ends, [[3, 2], [1, 4], [2, 2], [1, 3]][2*int(i >= 4)+i%2])
        T.assertEqual(ref.decode(row["trials"][0])[1-actor], [1]*4)
        if i < 4:
            ref.same(row["past"], [[1, 0, 2], [9, 0, 12], [16, 0, 17]])
            ref.same([row["choices"][name][0] for name in ("recent", "double", "reserve", "contrast")],
                     [1, 0, 1, 0])


def fieldwork(races, data, stats, alignment, segments, histories, hidden):
    orders = [row["order"] for row in races]
    T.assertEqual(Counter(o[0] for o in orders if len(set(o)) == 1), {"0": 5, "1": 3})
    T.assertEqual(sum(v != w for o in orders for v, w in zip(o, o[1:])), 17)
    rows = stats["scores"]["later"]
    compare(rows, "recent", 60, 6, 276, 14, 208, -1050, 1531)
    compare(rows, "contrast", 104, 0, 154, 0, 294, 486, 1208)
    shifts(data, stats, "contrast", [420])
    shifts(data, stats, "recent", [480])
    take(rows["contrast"], "left_saved right_saved", 150, 336)
    controls(rows, "contrast", [0, 0, 28, 18, 68], [0, 0, 6, 0, 0])
    take(rows["recent_mismatch"], "joint itemwise_joint", 92, 36)
    take(stats["work"]["later"]["contrast"], "outside ties queue", 2670, 3030, 6060)
    take(stats["work"]["later"]["now"], "ties queue", 4608, 9216)
    receipt = stats["receipts"]["later"]["contrast"]
    take(receipt["trial_late"], "impossible open false_joint", 465, 111, 7)
    take(receipt["base_late"], "hidden_joint", 46)
    take(receipt["both_late"], "hidden_joint", 32)
    unilateral = [r for r in data if len(set(r["case"][3])) == 1]
    T.assertEqual(len(unilateral), 288)
    T.assertEqual(sum(all(s in r["arms"]["now"][2] for s in "01") for r in data), 212)
    T.assertFalse(any(joint(r, m) for r in unilateral for m in ["recent", "contrast"]))
    T.assertEqual(sum(sum(total(r, "now")) > sum(total(r, "contrast")) for r in unilateral), 128)
    keys = "count paired reported false_gain hidden_gain equal_order change_for_base paired_net reported_net"
    take(alignment["recent"]["cycle"], keys, 576, 60, 6, 4, 58, 72, 58, -1050, -1050)
    take(alignment["contrast"]["cycle"], keys, 576, 104, 36, 12, 80, 72, 80, 486, 486)
    take(alignment["contrast"]["grid"], "false_gain hidden_gain", 241, 1410)
    ref.same(data[111]["arms"]["contrast"], data[183]["arms"]["contrast"])
    ref.same([total(data[i], "now") for i in (111, 147, 183)], [[18, 30], [18, 30], [16, 32]])
    ref.same(total(data[111], "contrast"), [16, 27])
    ref.same([joint(data[i], "contrast") for i in (111, 183)], [True, False])
    keys = "helpful_wait costly_wait missed_wait timely_now regret baseline_saving"
    for segment, values in zip(segments["contrast"]["segments"], [
            (0, 0, 1152, 3456, 1152, 0), (284, 340, 794, 3190, 1370, -144),
            (594, 398, 422, 3194, 1024, 264), (626, 428, 364, 3190, 948, 366)]):
        take(segment, keys, *values)
    take(segments["contrast"]["segments"][-1], "peer_gain_wait peer_loss_wait", 192, 14)
    h = histories["contrast"]
    ref.same([r["fewest_errors"] for r in h["segments"]], [778, 130, 60, 192])
    take(h["segments"][-1], "contexts ambiguous_contexts ambiguous_jobs errors", 760, 98, 2890, 792)
    ref.same(h["examples"][-1], [[0, 0, 12], [324, 1, 12]])
    keys = "groups mixed mixed_cases mixed_joint possible certain observed"
    take(hidden["recent"]["totals"], keys, 248, 24, 128, 30, 208, 0, 60)
    take(hidden["contrast"]["totals"], keys, 202, 24, 162, 56, 284, 0, 104)
    ref.same(hidden["contrast"]["totals"]["proof_sizes"],
             {"3": 6, "4": 68, "5": 12, "6": 6, "7": 8, "8": 4})
    ref.same(hidden["contrast"]["cases"][111]["facts"], [1, 3])
    ref.same(hidden["contrast"]["cases"][111]["hidden"], [7, 9, 11, 13, 15])
