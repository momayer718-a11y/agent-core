"""Check the numerical statements against the regenerated tables."""

from unittest import TestCase

T = TestCase()


def numbers(row, fields, *wanted):
    T.assertEqual(tuple(row[key] for key in fields.split()), wanted)


def totals(record, names):
    return [[sum(row[j] for row in record["arms"][name][0]) for j in (4, 5, 6)] for name in names.split()]


def first(data, figures):
    T.assertEqual(len(data), 36)
    summary = figures["groups"]["all"]
    numbers(summary["habit"], "gain a_saved b_saved c_saved", 36, 108, 0, 0)
    for name, gain, bad, saved, good, err, miss in [
            ("any", 6, 30, 96, 156, 60, 0), ("exact", 36, 0, 78, 78, 0, 78),
            ("exact_erase", 36, 0, 54, 54, 0, 102), ("exact_cross", 36, 0, 54, 54, 0, 102),
            ("exact_sticky", 0, 36, -36, 78, 114, 78)]:
        numbers(summary[name], "gain harm a_saved hits wrong missed", gain, bad, saved, good, err, miss)
    numbers(summary["exact"], "deletion_points deletion_pairs order_changes diff_erase diff_cross", 78, 78, 0, 24, 24)
    numbers(summary["exact"], "unseen new_miss reused earned early_cost isolated", 108, 78, 0, 42, 36, 78)
    T.assertEqual(totals(data[0], "keep exact exact_erase"), [[55, 16, 16], [52, 16, 16], [53, 16, 16]])
    T.assertEqual(totals(data[1], "keep exact"), [[53, 16, 16], [51, 16, 16]])
    T.assertEqual(figures["rows"][0][0]["exact"][2], [10, 12, 14])
    T.assertEqual(figures["rows"][1][0]["exact"][2], [10, 14])


def paired(row, totals_by_treatment):
    for tag, values in totals_by_treatment.items():
        numbers(row[tag], "acted gain harm transfer a_saved c_saved", *values)


def opening(data, savings, entry):
    """Check per setting that learning has a price and then pays off."""
    for record in data:
        arms = record["arms"]
        keep, direct, paid = (arms[tag][0][:4] for tag in ("keep", "bare", "paid"))
        T.assertEqual([row[1] for row in keep], [0, 1, 1, 1])
        T.assertEqual([row[5:7] for row in direct], [row[5:7] for row in keep])
        T.assertEqual(sum(x[4]-y[4] for x, y in zip(direct, keep)), savings)
        T.assertEqual(sum(x[4]-y[4] for x, y in zip(keep, paid)), entry)


def second(data, figures, certificate):
    T.assertEqual(len(data), 450)
    opening(data, 6, 2)
    summary = figures["groups"]["all"]
    numbers(summary["habit"], "gain a_saved", 450, 2700)
    paired(summary, {"any": (432, 0, 432, 78, 486, 738),
                     "exact": (288, 192, 96, 96, 468, 0),
                     "direction": (396, 180, 216, 90, 342, 126),
                     "direction_erase": (270, 132, 138, 66, 180, 72),
                     "direction_cross": (234, 132, 102, 66, 216, 36),
                     "direction_sticky": (396, 48, 348, 24, -1458, 1134)})
    d = summary["direction"]
    numbers(d, "drops isolated runs edge none reused witness", 720, 486, 72, 72, 162, 18, 12)
    numbers(d, "deletion_points order_changes diff_erase diff_cross", 648, 0, 252, 288)
    numbers(d, "new_acts own_new_hit own_new_bad new_hit earned", 252, 126, 126, 84, -558)
    numbers(summary["exact"], "reused new_acts a_faster c_slower earned", 0, 0, 468, 156, -432)
    numbers(figures["groups"]["carry"]["direction"], "own_new_bad own_new_hit", 126, 0)
    numbers(figures["groups"]["bind"]["direction"], "own_new_hit own_new_bad", 126, 0)
    T.assertEqual(len(certificate["pairs"]), 225)
    T.assertEqual(sum(k is not None for i, j, k in certificate["pairs"]), 126)
    T.assertEqual(len(certificate["triples"]), 150)
    for label, values in [
            ("own", (5400, 861, 57, 972, 414, 1962, 1404)),
            ("safe", (5400, 861, 351, 2376, 840, 1308, 0)),
            ("new_own", (2052, 249, 57, 972, 414, 1494, 936)),
            ("new_safe", (2052, 249, 225, 1908, 684, 996, 0))]:
        numbers(certificate["groups"][label], "count groups mixed covered least possible certain", *values)
    T.assertEqual(totals(data[108], "keep direction direction_sticky"),
                  [[55, 16, 16], [52, 16, 16], [62, 16, 16]])
    T.assertEqual(totals(data[109], "keep direction"), [[55, 16, 37], [52, 16, 46]])
    T.assertEqual(totals(data[110], "keep direction"), [[55, 16, 31], [52, 16, 22]])
    T.assertEqual(figures["rows"][108][0]["direction"][2], [8, 12, 14])
    T.assertIn([8, [4, 6], 0], figures["rows"][108][1]["direction"][1])
    T.assertIn([12, [8], 0], figures["rows"][111][1]["direction"][1])
    T.assertEqual([data[111]["arms"][tag][0][8][4] for tag in ("keep", "direction")], [3, 5])
    T.assertEqual([data[i]["arms"]["keep"][0][8][2] for i in (108, 111)], [2, 1])
    left, right = (data[i]["arms"]["direction"][0] for i in (108, 111))
    T.assertEqual([x[:4] for x in left[:8]], [x[:4] for x in right[:8]])
    T.assertEqual([left[8][0], right[8][0]], [4, 4])
    T.assertEqual([left[8][7], right[8][7]], [3, 0])
    T.assertEqual([left[12][1], right[12][1]], [0, 1])
    T.assertEqual(sum(a["direction"][0][0][0] < a["paid"][0][0][0] for a, b in figures["rows"]), 72)
    T.assertEqual(sum(not any(x[4] < y[4] for x, y in zip(r["arms"]["bare"][0][4:],
                                                              r["arms"]["keep"][0][4:])) for r in data), 18)


def third(samples, data, figures, certificate):
    opening(data, 3, 1)
    T.assertEqual(samples[0]["word"], "022670270157")
    source = figures["source"]
    T.assertEqual(source["permutations"], 24)
    T.assertEqual(source["unique"], 32)
    T.assertEqual([source["ranks"][str(i)] for i in range(4)], [93, 99, 87, 105])
    T.assertEqual([source["observed"][str(i)] for i in range(8)], [93, 27, 38, 26, 34, 32, 29, 105])
    table = figures["measured"]
    summary = table["groups"]["all"]
    numbers(summary["habit"], "gain a_saved", 576, 1728)
    paired(summary, {"any": (576, 66, 510, 123, 1710, 0), "exact": (471, 314, 157, 157, 1347, 0),
                     "direction": (501, 288, 213, 151, 1344, 0), "neutral": (531, 354, 177, 177, 1701, 0),
                     "same": (489, 316, 173, 163, 1560, 0), "neutral_erase": (516, 344, 172, 172, 1449, 0),
                     "neutral_cross": (486, 320, 166, 160, 1131, 0),
                     "neutral_sticky": (531, 16, 515, 114, 708, 0)})
    for tag, expected in [("exact", [0, 0, 0, 0]), ("direction", [153, 75, 78, 50]),
                          ("neutral", [354, 354, 0, 236]), ("same", [243, 228, 15, 152])]:
        numbers(summary[tag], "new_acts own_new_hit own_new_bad new_hit", *expected)
    row = summary["neutral"]
    numbers(row, "drops isolated runs edge reused useful_reuse witness", 1701, 783, 318, 228, 150, 100, 100)
    numbers(row, "a_slower c_slower c_faster earned early_cost none", 0, 567, 567, 1125, 576, 192)
    numbers(row, "diff_erase diff_cross order_changes", 237, 219, 0)
    numbers(summary["neutral_cross"], "a_slower", 6)
    numbers(summary["exact"], "witness isolated", 114, 777)
    for key, vals in [("out2", (0, 177, -1134)), ("out3", (177, 0, 1134)), ("out6", (177, 0, 0))]:
        numbers(table["groups"][key]["neutral"], "gain harm c_saved", *vals)
    for key, values in [
            ("own", (6912, 1524, 115, 615, 3366, 2445)), ("safe", (6912, 1524, 771, 1413, 2244, 0)),
            ("new_own", (2880, 498, 115, 615, 2019, 1098)), ("new_safe", (2880, 498, 416, 964, 1346, 0))]:
        numbers(certificate["groups"][key], "count groups mixed least possible certain", *values)

    cases = paid_gain = paid_win = first_repeat = combined = 0
    buckets = {}
    for i, (record, (bills, _)) in enumerate(zip(data, table["rows"])):
        local = record["arms"]["neutral"][0]
        keep = record["arms"]["keep"][0]
        single, new = bills["neutral"][2:]
        cases += bool(new)
        before = bills["paid"][0][0][0]
        wins = (bills["neutral"][0][0][0] < bills["keep"][0][0][0]
                and all(x[j] <= y[j] for x, y in zip(local, keep) for j in (4, 5, 6)))
        if bills["neutral"][0][0][0] < before:
            paid_gain += 1
            paid_win += wins
        if any(k in new and any(m > k and local[m][0] == local[k][0] for m in single) for k in single):
            first_repeat += 1
            combined += wins
        for k in range(4, 16):
            if local[k][0] not in [r[0] for r in local[:k]]:
                key = tuple((r[0], r[2]-r[1]) for r in local[:k]), local[k][0]
                buckets.setdefault(key, set()).add((local[k][1], local[k][4] < keep[k][4]))
    T.assertEqual((cases, paid_gain, paid_win, first_repeat, combined), (255, 441, 294, 15, 10))
    T.assertTrue(all(entries in ({(0, True)}, {(1, False)}) for entries in buckets.values()))
    T.assertEqual(totals(data[39], "keep neutral neutral_sticky"),
                  [[53, 16, 16], [51, 16, 16], [55, 16, 16]])
    T.assertEqual(totals(data[40], "keep neutral"), [[53, 16, 32], [51, 16, 36]])
    T.assertEqual(totals(data[41], "keep neutral"), [[53, 16, 24], [51, 16, 20]])
    example = data[39]["arms"]["neutral"][0]
    T.assertEqual([(example[i][0], example[i][1], example[i][2]-example[i][1])
                   for i in (4, 6, 7, 8, 9)],
                  [(1, 1, 1), (4, 1, 0), (0, 1, 0), (5, 0, 1), (3, 1, 0)])
    T.assertEqual([example[i][7] for i in (6, 7)], [0, 0])
    repeat = data[60]["arms"]["neutral"][0]
    T.assertNotIn(2, [event[0] for event in repeat[:10]])
    T.assertEqual([repeat[i][0] for i in (10, 13)], [2, 2])
    T.assertEqual([event[1] for event in repeat[9:15]], [1, 0, 1, 1, 0, 1])
    T.assertEqual(table["rows"][60][0]["neutral"][2:], [[10, 13], [10]])
    T.assertEqual([data[6]["arms"][tag][0][14][4] for tag in ("keep", "same")], [3, 4])
    T.assertEqual([v[0] for v in totals(data[6], "keep same")], [57, 54])


def alignment(data, output):
    numbers(output["changes"], "added cancelled added_known kept lost gained connected worse_a",
            354, 0, 0, 636, 141, 147, 141, 0)
    for label, vals in [("repeat", (135, 36, 15, 390)), ("criterion", (90, 24, 10, 452))]:
        T.assertEqual(tuple(output["changes"][label+"_"+k] for k in ("11", "10", "01", "00")), vals)
    numbers(output["probes"], "count short long both neither short_rows long_rows",
            354, 273, 273, 216, 24, 282, 273)
    for example in [[39, 8, [6, 7], [4]], [60, 10, [], [4]], [108, 13, [], []]]:
        T.assertIn(example, output["borrowed"])
    T.assertEqual(output["positions"][30], [[12, 13], [], [11], [], [11], [1, 1], [0, 0]])
    T.assertEqual(output["positions"][60], [[10], [], [], [10], [], [0, 0], [1, 1]])
    T.assertEqual(totals(data[30], "keep exact neutral"), [[57, 16, 16], [54, 16, 16], [52, 16, 16]])


def scope(report):
    T.assertEqual(report["changes"], [])
    numbers(report["counts"]["all"]["neutral"], "count possible certain hit wrong", 6144, 3840, 3267, 2448, 0)
    for label, results in [("exact", (0, 0, 0, 0, 1347)), ("direction", (336, 168, 81, 168, 1266)),
                           ("neutral", (528, 528, 528, 0, 819)), ("same", (384, 348, 300, 36, 1047))]:
        numbers(report["counts"]["novel"][label], "count possible certain mixed", 2688, 1920, 1347, 987)
        numbers(report["counts"]["novel"][label], "used hit guaranteed wrong avoidable_miss", *results)
    for example in ([3, "bind", 7, 3, 0, "01", "1110"], [3, "bind", 1, 1, 1, "1", "1111"],
                    [3, "bind", 24, 0, 1, "1", "1101"]):
        T.assertIn(example, report["rows"])
