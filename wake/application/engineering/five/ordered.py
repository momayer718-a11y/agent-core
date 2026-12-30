"""Controlled reuse of measured priority tapes, with an intentionally broken pairing."""

from collections import Counter

import grading
from runs import measure
from transfer import calendars
from variants import MAIN


def scheduled(races):
    for race in races:
        for left in calendars(1):
            for right in calendars(1):
                yield ["later", left, right, race["order"]]


def alignment(records):
    """Fix a trial and vary its comparison base. Also count the changes per base."""
    rows = {}
    for label in MAIN:
        cyclic, full = Counter(), Counter()
        by_position = []
        for i, record in enumerate(records):
            case = record["case"]
            work = grading.jobs(case)
            own_base = grading.times(work, record["arms"]["now"])
            own_trial = grading.times(work, record["arms"][label])
            for at in range(16):
                j = 36*at+i%36
                adjacent = records[j]
                grading.CHECK.assertEqual(adjacent["case"][:3], case[:3])
                alternate = grading.times(work, adjacent["arms"][label])
                its_base = grading.times(work, adjacent["arms"]["now"])
                broken = grading.detail(work, own_base, alternate)
                truth = grading.detail(work, its_base, alternate)
                base_truth = grading.detail(work, own_base, own_trial)
                codes = dict(count=1, paired=truth["joint"], reported=broken["joint"],
                             false_gain=broken["joint"] and not truth["joint"],
                             hidden_gain=not broken["joint"] and truth["joint"],
                             change_for_base=broken["joint"] != base_truth["joint"],
                             paired_net=truth["net"], reported_net=broken["net"],
                             left_difference=broken["left_saved"]-truth["left_saved"],
                             right_difference=broken["right_saved"]-truth["right_saved"],
                             equal_order=case[-1] == adjacent["case"][-1],
                             same_totals=not grading.detail(work, own_base, its_base)["shift"])
                full.update({k: int(v) for k, v in codes.items()})
                if at == (i//36+1)%16:
                    cyclic.update({k: int(v) for k, v in codes.items()})
                    by_position.append([i, j, int(truth["joint"]), int(broken["joint"]),
                                        int(base_truth["joint"]), codes["left_difference"]])
        rows[label] = {"cycle": cyclic, "grid": full, "paired_indices": by_position}
    return rows


def alternatives(records):
    """One-wave arithmetic only, holding the other offer fixed. No new training runs."""
    summaries = {}
    for label in MAIN:
        blocks = [Counter() for _ in range(4)]
        totals = Counter()
        for entry in records:
            case = entry["case"]
            arrivals = grading.jobs(case)
            base = grading.times(arrivals, entry["arms"]["now"])
            acted = grading.times(arrivals, entry["arms"][label])
            good = [0, 0]
            wrong = 0
            for k, first in enumerate(case[-1]):
                ids = ["A"+str(k), "B"+str(k)]
                for s in (0, 1):
                    key, other = ids[s], ids[1-s]
                    here = arrivals[key][1]
                    offered, _, done = acted[key]
                    peer, _, peer_done = acted[other]
                    move = offered-here
                    changed = here+1-move
                    alt_end = changed + 1 + 2*int(peer == changed and int(first) != s)
                    alt_peer = peer + 1 + 2*int(peer == changed and int(first) == s)
                    grading.CHECK.assertNotEqual(done, alt_end)
                    cheaper = done < alt_end
                    original_loss = base[key][-1] > here+1
                    if move:
                        if original_loss:
                            good[s] += 1
                        else:
                            wrong += 1
                    blocks[k//4].update(dict(jobs=1, waits=move,
                        helpful_wait=int(move and cheaper), costly_wait=int(move and not cheaper),
                        missed_wait=int(not move and not cheaper), timely_now=int(not move and cheaper),
                        peer_gain_wait=int(move and peer_done < alt_peer),
                        peer_loss_wait=int(move and peer_done > alt_peer),
                        regret=max(0, done-alt_end), baseline_saving=base[key][-1]-done,
                        wait_on_loss=int(move and original_loss), wait_elsewhere=int(move and not original_loss)))
            observed = grading.detail(arrivals, base, acted)
            totals.update(dict(count=1, only_wait_on_loss=int(not wrong),
                               both_use_wait=int(all(good) and not wrong),
                               some_other_wait=int(bool(wrong)), joint=observed["joint"],
                               itemwise_joint=observed["itemwise_joint"]))
            grading.CHECK.assertEqual(not wrong, observed["each_safe"])
            grading.CHECK.assertEqual(bool(all(good) and not wrong), observed["itemwise_joint"])
        summaries[label] = {"segments": blocks, "whole": totals}
    return summaries


def histories(records):
    """Full local histories from the rollout. Freeze the counterpart's current action."""
    result = {}
    for name in MAIN:
        groups = {}
        for i, record in enumerate(records):
            case = record["case"]
            work = grading.jobs(case)
            log = grading.times(work, record["arms"][name])
            for side, owner in enumerate("AB"):
                past = []
                for k, winner in enumerate(case[-1]):
                    key = owner+str(k)
                    at = work[key][1]
                    offer, _, end = log[key]
                    other = log["BA"[side]+str(k)][0]
                    costs = [wait + 1 + 2*int(other == at+wait and int(winner) != side)
                             for wait in (0, 1)]
                    memory = (at, tuple(past))
                    choice = offer-at
                    grading.CHECK.assertEqual(end-at, costs[choice])
                    groups.setdefault(memory, []).append(([i, side, k], choice, costs))
                    past.append((at, choice, end))

        summary = [Counter() for _ in range(4)]
        witness = [None]*4
        for (_, past), seen in groups.items():
            stage = len(past)//4
            grading.CHECK.assertEqual(len({act for _, act, _ in seen}), 1)
            actual = seen[0][1]
            cheaper = [[pos for pos, act, cost in seen if cost[o] < cost[1-o]] for o in (0, 1)]
            counts = list(map(len, cheaper))
            harm = [sum(max(0, cost[o]-cost[1-o]) for _, act, cost in seen) for o in (0, 1)]
            unclear = all(counts)
            summary[stage].update(dict(contexts=1, jobs=len(seen),
                ambiguous_contexts=int(unclear), ambiguous_jobs=len(seen) if unclear else 0,
                fewest_errors=min(counts), errors=counts[1-actual],
                least_excess=min(harm), excess=harm[actual]))
            if unclear:
                pair = [min(cheap) for cheap in cheaper]
                if witness[stage] is None or pair < witness[stage]:
                    witness[stage] = pair
        result[name] = dict(segments=summary, examples=witness)
    return result


def third(races, progress=None):
    data = measure(scheduled(races), MAIN, progress)
    return data, grading.summarize(data, list(MAIN)), alignment(data), alternatives(data), histories(data)
