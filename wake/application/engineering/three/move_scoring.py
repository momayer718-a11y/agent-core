"""Score the same requests for every precommitted rule and delivery pattern."""

from collections import Counter
from unittest import TestCase

from decisionlog import replay
from move_policy import ARMS, MODES, PORTS, RULES

CHECK = TestCase()


def rows_from_trace(trace):
    events = []
    CHECK.assertEqual(trace[0][0], "S")
    bound = trace[0][1]
    CHECK.assertEqual(sorted(bound["targets"]), list(ARMS))
    CHECK.assertEqual((len(trace) - 1) % 4, 0)
    for index in range(1, len(trace), 4):
        block = trace[index:index + 4]
        CHECK.assertEqual("".join(part[0] for part in block), "QPRO")
        query, predictions, outcome, receipts = [value for _, value in block]
        tick = 1 + index // 4
        CHECK.assertEqual([p["id"] for p in predictions], [a + "." + str(tick) for a in ARMS])
        CHECK.assertEqual([r["id"] for r in receipts], [p["id"] for p in predictions][::-1])
        for arm, p in zip(ARMS, predictions):
            CHECK.assertEqual((p["tick"], p["query"], p["version"], p["hold"]),
                              (tick, query, bound["version"], bound["targets"][arm] == query))
            CHECK.assertIsNotNone(p["proposal"])
        CHECK.assertIn(outcome, ("ready", "busy"))
        for r in receipts:
            CHECK.assertEqual((r["outcome"], r["tick"]), (outcome, tick))
        events.extend(predictions)
        events.extend(receipts)
    groups = {a: [] for a in ARMS}
    for row in replay(events):
        CHECK.assertIsNotNone(row["outcome"])
        groups[row["id"].rsplit(".", 1)[0]].append(row)
    return groups


def score(trace, summary):
    groups = rows_from_trace(trace)
    for mode in MODES:
        caught = {}
        bag = summary.setdefault(mode, {})
        for rule in RULES:
            rows = groups[mode + "." + rule]
            CHECK.assertEqual(sorted(row["query"] for row in rows), list(PORTS))
            CHECK.assertEqual(sum(row["hold"] for row in rows), 1)
            stats = bag.setdefault(rule, Counter(
                runs=0, clean=0, clean_cost=0, held=0, early=0, onsite=0, missed=0,
                saved=0, cost=0, retained=0, remaining=0, pending=0, unanswered=0,
                gained=0, lost=0))
            stats["runs"] += 1
            caught[rule] = False
            first = None
            for row in rows:
                h = row["hold"]
                stats["held"] += int(h)
                if row["proposal"] == row["outcome"]:
                    stats["cost" if h else "retained"] += 1
                else:
                    stats["saved" if h else "remaining"] += 1
                    if first is None:
                        first = row["tick"]
                        caught[rule] = h
                        stats["early" if h else "missed"] += 1
                        if h:
                            stats["lead" + str(first)] += 1
            if first is None:
                stats["clean"] += 1
                stats["clean_cost"] += 1
        for rule in RULES:
            bag[rule]["gained"] += int(caught[rule] and not caught["live"])
            bag[rule]["lost"] += int(caught["live"] and not caught[rule])


def finish(summary):
    for bag in summary.values():
        for method, counts in bag.items():
            record = dict(counts)
            record["lead"] = [record.pop("lead" + str(i), 0) for i in range(1, 4)]
            record["feedback_only_first"] = record["missed"]
            CHECK.assertEqual(record["runs"], 432)
            CHECK.assertEqual(record["held"], record["runs"])
            CHECK.assertEqual(record["early"] + record["missed"] + record["clean"], 432)
            CHECK.assertEqual(record["early"], sum(record["lead"]))
            CHECK.assertEqual(record["saved"] + record["cost"], record["held"])
            CHECK.assertEqual(record["remaining"] + record["retained"], 864)
            CHECK.assertEqual(record["early"], bag["live"]["early"] + record["gained"] - record["lost"])
            bag[method] = record
    return summary
