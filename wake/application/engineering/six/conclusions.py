"""Connect report statements to replayed evidence. None of this code is a selector."""

from unittest import TestCase

from grade import stats

T = TestCase()


def require(row, keys, *counts):
    T.assertEqual(tuple(row[k] for k in keys.split()), counts)


def first(data, summary):
    T.assertEqual(len(data), 72)
    all_cases = summary["counts"]["all"]
    require(all_cases["old"], "gain clean a_saved b_saved", 72, 72, 360, 0)
    for name, gain, harm, net in [
            ("stop", 18, 36, -66), ("gap", 12, 24, -48), ("single", 8, 12, -16),
            ("single_mask", 0, 0, 0), ("single_swap", 4, 12, -32)]:
        require(all_cases[name], "gain clean harm net", gain, gain, harm, net)
    require(all_cases["single_choices"], "absent last available drop false_stop clean_start flipped",
            18, 18, 36, 20, 12, 4, 36)
    require(all_cases["calendar"], "slower more_ties", 48, 9)
    for i, held, dropped in ((1, 26, 31), (25, 25, 20), (49, 27, 32)):
        case = data[i]["arms"]
        T.assertEqual(stats(case["keep"])[0][0], held)
        T.assertEqual(stats(case["stop"])[0][0], dropped)
        T.assertEqual(summary["timing"][i]["cert"], [88, 88, 100, None])
    T.assertEqual(data[25]["arms"]["single"][0][6], [75, 1, 76, 77, 88])
    T.assertEqual(data[49]["arms"]["single"][0][6], [75, 1, 76, 79, 88])
    T.assertEqual(data[29]["arms"]["keep"][0], data[53]["arms"]["keep"][0])


def second(data, summary, groups, scripts):
    values = summary["counts"]["all"]
    require(values["old"], "gain clean a_saved b_saved", 288, 288, 2880, 0)
    for name, harm, a, b, net_a, net_b in [
            ("single", 48, 24, 24, 24, -216), ("guard", 36, 12, 24, 96, -216)]:
        require(values[name], "gain clean harm hurt_a hurt_b transfer a_saved b_saved",
                32, 32, harm, a, b, 24, net_a, net_b)
        require(values[name+"_choices"], "absent last available clean_start", 72, 72, 144, 16)
    require(values["single_choices"], "drop flipped", 80, 144)
    require(values["guard_choices"], "drop flipped", 68, 132)
    require(values["flip"], "gain harm net", 0, 12, -72)
    require(values["calendar"], "slower more_ties hurt_b", 192, 36, 18)
    available = [row for row in summary["timing"] if row["at"] not in (None, 11)]
    T.assertEqual([sum(row["force"] == k for row in available) for k in ("helps", "harms")], [48, 96])
    require(groups["all"]["before"], "count groups minority mixed mixed_cases", 144, 16, 44, 12, 132)
    require(groups["all"]["kept"], "count groups minority mixed mixed_cases", 144, 16, 44, 12, 132)
    for method in ["before", "kept", "stopped"]:
        require(groups["A"][method], "count groups minority mixed", 72, 12, 24, 12)
    require(groups["B"]["stopped"], "mixed minority", 0, 0)
    for i, record in enumerate(data):
        if record["case"][2:4] == [0, "B"]:
            T.assertEqual(record["arms"]["guard"][1], record["arms"]["keep"][1])
            T.assertTrue(all(x[3] <= y[3] for x, y in
                             zip(record["arms"]["guard"][0], record["arms"]["keep"][0])))
    for i, a, b in ((97, 26, 22), (193, 29, 29), (105, 26, 22), (201, 26, 22),
                    (113, 27, 23), (209, 27, 35)):
        r = data[i]["arms"]
        T.assertEqual([stats(r[k])[0][0] for k in ("keep", "guard")], [a, b])
        T.assertEqual(summary["timing"][i]["cert"], [84, 84, 94, None])
    T.assertEqual(data[105]["arms"]["guard"][0], data[201]["arms"]["guard"][0])
    T.assertEqual([stats(data[201]["arms"][k])[1][0] for k in ("keep", "guard")], [39, 51])
    T.assertEqual(len(scripts), 96)
    for item in scripts:
        who = data[item["pair"][0]]["case"][3]
        T.assertEqual(len(item["equal"]), 64 if who == "A" else 1)
        T.assertEqual(item["later"], [])
        T.assertIn(len(item["useful"]), [0, 6])
    T.assertEqual(sum(bool(x["useful"]) for x in scripts), 24)
    T.assertIn(47, scripts[9]["useful"])


def third(samples, source, field, final):
    T.assertEqual(source, {"frequencies": {"2": 16, "3": 15, "4": 1},
                           "unique": 12, "first": 81, "second": 79, "switches": 138})
    T.assertEqual(samples[0]["advances"], "11010")
    T.assertEqual(len(field), 540)
    full = final["full"]
    cases = [field[i] for i in full["index"]]
    T.assertEqual(len(cases), 1152)
    for batch, name, acts, gain, harm, transfer, a, b in [
            ("first", "single", 640, 256, 384, 192, 1152, -1728),
            ("first", "guard", 544, 256, 288, 192, 1584, -1728),
            ("full", "single", 640, 280, 360, 180, 1740, -1140),
            ("full", "guard", 544, 268, 276, 180, 1584, -1140)]:
        table = final[batch]["main"]["counts"]["all"]
        require(table[name], "gain clean harm transfer a_saved b_saved", gain, 256, harm, transfer, a, b)
        T.assertEqual(table[name+"_choices"]["drop"], acts)
    for name, count in (("single", 24), ("guard", 12)):
        require(final["changes"][name], "different_actions different_class harms_to_helps", 0, count, count)
    require(full["groups"]["all"]["before"], "groups mixed mixed_cases minority", 20, 16, 1117, 346)
    require(full["main"]["counts"]["all"]["calendar"], "slower more_ties", 1024, 192)
    restricted = [r["work"]["arms"] for r in cases if r["work"]["case"][2:4] == [0, "B"]]
    T.assertEqual(len(restricted), 288)
    T.assertEqual(sum(s["guard"][0] != s["keep"][0] for s in restricted), 64)
    for r in restricted:
        T.assertEqual(r["guard"][1], r["keep"][1])
        T.assertTrue(all(x[3] <= y[3] for x, y in zip(r["guard"][0], r["keep"][0])))
    local = full["local"]["counts"]["all"]
    for name, acts, gain, both, harm, a, b in [
            ("window", 320, 320, 96, 0, 784, 294), ("blank", 0, 0, 0, 0, 0, 0),
            ("opposite", 832, 256, 0, 576, 392, -882), ("clock", 1152, 576, 96, 576, 1176, -588)]:
        require(local[name], "acted gain clean both harm a_saved b_saved", acts, gain, gain, both, harm, a, b)
    require(local["window"], "direct_jobs free a_faster b_faster", 490, 128, 490, 147)
    require(final["first"]["local"]["counts"]["all"]["window"], "acted direct_jobs", 0, 0)
    certs = [row["cert"] for row in full["main"]["timing"]]
    T.assertEqual(certs[0], [87, 88, 100, None])
    T.assertEqual(sum(v[1] == v[0]+1 for v in certs), 80)
    T.assertEqual(sum(v[1] == v[0] for v in certs), 1072)
    for i, totals in [(12, [25, 24, 25, 24, 20, 24, 23, 24]), (25, [25, 36, 25, 42, 20, 44, 23, 38])]:
        work = cases[i]["work"]
        arms = work["arms"]
        T.assertEqual(arms["guard"][:2], arms["single"][:2])
        results = [work["calm"], arms["keep"], arms["guard"], cases[i]["extra"]["window"]]
        T.assertEqual([s[0] for trace in results for s in stats(trace)], totals)


def boundary(data, field, full):
    require(data["calm"]["all"], "count gain clean both harm hurt_b a_saved b_saved",
            1152, 128, 128, 0, 1024, 96, -1808, -192)
    require(data["calm"]["both"], "count gain both harm transfer a_saved b_saved",
            96, 0, 0, 96, 96, 147, -192)
    for tag in ("keep", "window"):
        row = data[tag]
        require(row["counts"], "groups decisions mixed_groups mixed_decisions safe", 164, 5184, 108, 4409, 2022)
        require(row["counts"], "robust_groups robust_decisions acted hit missed extra harmful_action",
                30, 490, 490, 490, 0, 0, 0)
        T.assertEqual(row["rows"][0], [0, 7, 48, 12, 0, [20, 7], [0, 7]])
    for i, end in [(0, 91), (20, 89)]:
        arms = field[full["index"][i]]["work"]["arms"]
        T.assertEqual(arms["keep"][0][7][:4], [87, 1, 89, 90])
        T.assertEqual(arms["stop"][0][7][:4], [87, 0, 88, end])
    both = 0
    for index in full["index"]:
        block = field[index]
        new = block["extra"]["window"]
        kept = block["work"]["arms"]["keep"]
        if all(x[0] > y[0] for x, y in zip(stats(kept), stats(new))):
            both += 1
            before = block["work"]["calm"]
            q = block["work"]["case"][-1].index("1")
            costs = [a[3]-a[0]-b[3]+b[0] for a, b in zip(new[1], before[1])]
            T.assertEqual(costs, [2*int(k == q) for k in range(12)])
    T.assertEqual(both, 96)
