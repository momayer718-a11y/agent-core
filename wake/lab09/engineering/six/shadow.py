"""Passive evidence under the unchanged habit, distinct from an active trajectory."""

from collections import Counter, defaultdict
from csv import DictReader
from pathlib import Path

from ledger import csv_text, summary
from world import unpack

DETAIL = ("runs no_early exposed no_difference last_only usable before_stop after_stop "
          "active_only active_late stopped_shared stopped_split identical_at_stop "
          "earlier_joint_loss survived").split()
KEYS = ("runs moments split_keys ambiguous_keys certain_split_keys mixed_now "
        "split_moments unsafe_at_same_history min_wrong").split()


def load(name):
    with Path(name+".csv").open(encoding="ascii", newline="") as f:
        return list(DictReader(f))


def visible(index, length):
    return index+1 if 0 <= index < length-1 else -1


def exposures(day, shared, split, totals):
    length = len(shared["keep"])
    a = day["B" if day["lead"] == "0" else "A"]
    keep = next((j for j, (x, y) in enumerate(zip(unpack(shared["keep"]), unpack(split["keep"]),
                                               strict=True)) if x[1] != y[1]), -1)
    heard = visible(keep, length)
    info = [int(day["case"]), keep, heard]
    for digit, rule in (("1", "one"), ("2", "two")):
        common_stop = int(shared["stop"+digit])
        split_stop = int(split["stop"+digit])
        active = int(shared["first_return"+digit])
        first_stop = min([q for q in (common_stop, split_stop) if q >= 0], default=-1)
        prior = heard >= 0 and (first_stop < 0 or heard <= first_stop)
        exposed_later = heard >= 0 and not prior
        induced = active >= 0 and first_stop >= 0 and active >= first_stop and (keep < 0 or active < keep)
        equal_at_stop = split_stop >= 0 and (keep < 0 or split_stop <= keep)
        assert not prior or active == keep
        assert not induced or not prior
        if equal_at_stop:
            assert common_stop == split_stop
        loss = common_stop >= 0 and 0 <= keep < common_stop
        for group in ("all", shared["group"]):
            totals[rule, group].update(runs=1, no_early="1" not in a, exposed=keep >= 0,
                                       no_difference=keep == -1, last_only=keep == length-1,
                                       usable=heard >= 0, before_stop=prior, after_stop=exposed_later,
                                       active_only=induced, active_late=active == length-1,
                                       stopped_shared=common_stop >= 0, stopped_split=split_stop >= 0,
                                       identical_at_stop=equal_at_stop, earlier_joint_loss=loss,
                                       survived=common_stop < 0 and split_stop >= 0)
        info.extend((first_stop, int(prior), int(induced), int(equal_at_stop)))
    return info


def outputs(stage):
    files = [load(stage+"_"+label) for label in ("days", "shared", "split")]
    totals, grouped = defaultdict(Counter), defaultdict(lambda: defaultdict(Counter))
    rows, witness = [], []
    seek = {}
    for day in files[0]:
        w = day["B" if day["lead"] == "0" else "A"]
        p = day["A" if day["lead"] == "0" else "B"]
        if w == p:
            seek[w] = int(day["case"])
    for day, shared, split in zip(*files, strict=True):
        assert day["case"] == shared["case"] == split["case"]
        rows.append(exposures(day, shared, split, totals))
        w = day["B" if day["lead"] == "0" else "A"]
        mate = files[1][seek[w]]
        assert mate["keep"] == split["keep"]
        assert all(v == (0, 4, 3) for v in unpack(mate["drop"])[5:])
        assert all(v == (0, 1, 1) for v in unpack(split["drop"])[5:])
        witness.append((day["case"], seek[w], len(w), split["stop1"], split["stop2"]))
        arrivals = [2, 10, 20, 30, 40]+[50+10*j-int(bit) for j, bit in enumerate(w)]
        for side, item in (("shared", shared), ("split", split)):
            old, alt = unpack(item["keep"]), unpack(item["drop"])
            # Adjacent pairs are isolated. Swapping only the current decision
            # gives the same two current times as the all-direct suffix.
            for i in range(5, len(arrivals)):
                key = tuple((arrivals[j]-arrivals[i], *old[j][:2]) for j in range(i))
                wait_cost = sum(old[i][:2])
                now_cost = sum(alt[i][:2])
                assert wait_cost != now_cost
                for group in ("all", item["group"]):
                    grouped[group][key].update([side, "wait" if wait_cost < now_cost else "act"])
    counts = defaultdict(Counter)
    for g, table in grouped.items():
        for row in table.values():
            mixed = row["wait"] > 0 and row["act"] > 0
            counts[g,].update(runs=1, moments=row["shared"]+row["split"],
                              split_keys=bool(row["split"]),
                              ambiguous_keys=bool(row["split"] and row["shared"]),
                              certain_split_keys=bool(row["split"] and not row["shared"]),
                              mixed_now=mixed, split_moments=row["split"],
                              unsafe_at_same_history=row["split"] if row["wait"] else 0,
                              min_wrong=min(row["act"], row["wait"]))
    return {
        stage+"_signals.csv": csv_text("case keep_return keep_visible first1 prior1 induced1 equal1 "
                                       "first2 prior2 induced2 equal2", rows),
        stage+"_exposure.csv": summary("method group", DETAIL, totals),
        stage+"_keys.csv": summary("group", KEYS, counts),
        stage+"_shadow.csv": csv_text("split_case shared_twin moments stop1 stop2", witness)}
