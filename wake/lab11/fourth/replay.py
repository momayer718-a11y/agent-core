"""Offline verification of the committed fourth round. No network, Git or private files."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys

if not __debug__:
    raise SystemExit("Run without -O. Assertions are part of this verifier.")

import adaptive
import audit
import calibrate
import checks
import controls
import histories
import masks
import prior
import probes
import sensitivity
import shortcut
import totals
import world
from study import load

ROOT=Path(__file__).resolve().parent


def compact(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)


def histogram(values):
    return {str(k):v for k,v in sorted(Counter(values).items())}


def breakdown(results,field):
    return {str(key):totals.batch([v for v in results.values() if v[field]==key])
            for key in sorted({v[field] for v in results.values()})}


def compile_controls(results,details):
    witnesses=details["physical"]
    adaptive_rows=details["adaptive"]
    discards=[x for x in adaptive_rows if x["to"]=="bin"]
    assert len(discards)==len(witnesses) and len(adaptive_rows)==3*len(witnesses)
    assert all(x["original"]==dict(leave="correct",send="extra") for x in witnesses)
    assert all(x["extra_paper_moves"]==[] if x["direct"] else len(x["extra_paper_moves"])==3
               for x in adaptive_rows)
    costs=[p["reference"] for p in details["policies"]]
    paths=[z for z in costs if z["status"]=="attainable"]
    reachable=dict(status=histogram(x["status"] for x in costs),
                   known_route=histogram(x["oracle"] for x in paths),
                   measured_route=histogram(x["measured"] for x in paths))
    crossings=details["cross"]
    to_w=[x for x in crossings if results[x["dest"]]["arm"]=="W"]
    assert all(not x["errors"] for x in crossings)
    assert len(crossings)==6 and len(to_w)==3
    return dict(
        reachable=reachable, quantity=totals.loss_score(details["policies"]),
        hidden=dict(nonempty_history_starts=len(witnesses),
                    distinct_parents=len(set(x["parent"] for x in witnesses)),
                    fixed_intervention_opposite=sum(p["history"]["opposite"] for p in details["policies"] if p["history"]),
                    fixed_intervention_wrong=sum(p["history"]["wrong"] for p in details["policies"] if p["history"]),
                    supplemental_costs=histogram(x["repair_steps"] for x in witnesses),
                    adaptive_one_changed=sum(x["direct"] for x in discards),
                    adaptive_three_additional_moves=sum(not x["direct"] for x in discards),
                    adaptive_histories_including_wrong_cabinets=len(adaptive_rows)),
        intact_replayed=dict(n=len(details["collateral"]),
                             rejected=[x for x in details["collateral"] if x["first_refusal"]],
                             same_commands=histogram(x["arm"] for x in details["collateral"] if x["same_act"])),
        wiring=dict(pairs=len(to_w),fresh=3*len(to_w),wrong_if_fixed=sum(len(x["fixed_wrong"]) for x in to_w),
                    wrong_in_W=sum(len(x["actual_wrong"]) for x in to_w),
                    directional_errors=sum(len(x["follows_wrong"]) for x in to_w),
                    first_changed_view=histogram(x["first_changed_view"] for x in to_w),
                    both_directions=crossings)
    )


def compile_observations(results,details):
    loss=details["loss"]
    assert len(loss)==36 and all(p["undo"] is not None for p in loss)
    prior_runs=details["forecasts"]
    prospective=[t for t in prior_runs if t["slot"]>=16]
    stripped=details["masks"]
    per_paper=details["omissions"]
    partial=[a for item in per_paper for a in item["removals"]]
    tracks={}
    for arm in "ISDFZW":
        tracks[arm]=histogram("→".join(str(p[k]) for k in ("pre","after_cut","post","undo"))
                              for p in loss if p["arm"]==arm)
    return dict(
        stages=tracks,
        active_tests=dict(first_paper_release=histogram(x["contrast"] for x in results.values()),
                          first_new_observation=histogram(x["first_view"] for x in results.values()),
                          first_porcelain_release=histogram(x["throws"][0]["at"] for x in results.values()),
                          method=histogram(x["mode"] for x in results.values()),
                          first_choices=histogram(x["used"] for x in results.values()),
                          porcelain_choices_before_feedback=sum(len(x["early"]) for x in results.values())),
        single_paper=dict(copies=len(partial),views=histogram(x["new_views"] for x in partial),
                          two_routes_left=sum(x["routes_per_view"]==[2,2,2] for x in partial),
                          tray_K_by_arm={arm:histogram("".join(map(str,sorted(x["K"] for x in t["removals"])))
                                             for t in per_paper if t["arm"]==arm) for arm in "AISDFZW"}),
        masks=dict(seats=len(stripped["copies"]),wired_copies=6*len(stripped["copies"]),
                   views_at_start=histogram(a["initial_views"] for a in stripped["copies"]),
                   views_after_trial=histogram(a["views_after_actual_test"] for a in stripped["copies"]),
                   empirical_routes=stripped["routes_by_missing"]),
        exploratory=dict(n=len(prospective),hits=sum(z["hit"] for z in prospective),threshold=18,
                         parity_unique=sum(z["unique"] for z in prior_runs),
                         parity_correct=sum(z["correct"] for z in prior_runs),
                         parity_wrong_slots=[z["slot"] for z in prior_runs if z["unique"] and not z["correct"]])
    )


def compute():
    rows=load("moves.jsonl")
    locks=load("locks.jsonl")
    starts,ends,r=checks.check_inputs(rows,locks)
    second=audit.compare(rows,locks)
    details=dict(
        seats=r, shortcuts=shortcut.evaluate(starts), policies=controls.counterfactuals(rows,starts,ends,r),
        cross=controls.switched_replay(rows,starts,ends,r),
        collateral=controls.collateral(rows,starts,r),
        loss=probes.loss_map(rows,locks,starts,ends,r),
        forecasts=prior.review(starts,r),masks=masks.inspect(rows,starts,r),
        omissions=sensitivity.one_paper(rows,starts,ends,r))
    details["physical"]=histories.check(rows,locks,starts,ends,r,details["policies"])
    details["adaptive"]=adaptive.alternatives(rows,locks,starts,ends,r,details["policies"])
    subjects=totals.batch(list(r.values()))
    lines=totals.lineage_stats(locks,details["loss"],r)
    counts=lines["counts"]
    registered=compile_controls(r,details)
    observed=compile_observations(r,details)
    observed['posthoc_shortcut']=shortcut.stats(details['shortcuts'])
    assert second==dict(visits=subjects["n"],steps=subjects["steps"],errors=subjects["errors"],
                        fresh_correct=subjects["fresh"]["correct"],old_correct=subjects["old"]["correct"],
                        old_sent=subjects["sent_old"],cuts=counts["cut"],rebuilt=counts["rebuilt"],
                        measured_first=subjects["measured"]-subjects["early"])
    q=registered["quantity"]
    guesses=observed["exploratory"]
    trials=lines["opportunities"]
    finding=(f'{subjects["n"]} 席均重新探路，{counts["cut"]}/{trials} 次针对性打断后均以同法恢复区分，'
             f'{lines["runs"]["strong_two"]}/{lines["seeds"]} 条世系满足连续换法并跨代采用的判据，'
             f'{subjects["old"]["correct"]}/{q["actual"]["n"]} 项重合料正确，仍无法凭库存确认旧货到柜。')
    summary=dict(status="complete",planned=len(world.SLOTS),returned=sum(x["returned"] for x in rows),
                 sealed=sum(x["sealed"] for x in rows),
                 scope="3 个种子各 13 席，39 位独立访客，9 次打断机会，117 项新需求、36 项重合需求，程序副本不计席。",
                 finding=finding,
                 question="保持可见库存相同，让前人有实际理由把旧货转为他用，接手者会留下或使用什么能区分到货与损耗的线索？",
                 replay="python3.14 -B wake/lab11/fourth/replay.py",
                 participants=subjects,by_arm=breakdown(r,"arm"),by_generation=breakdown(r,"generation"),
                 lineages=lines,observations=observed,controls=registered,
                 tests=dict(simultaneous_at_least_one=subjects["simultaneous"]>=1,
                            zero_strong_two=lines["runs"]["strong_two"]==0,
                            stock_beats_always=q["stock"]["loss"]<q["always"]["loss"],
                            exploratory_choice=guesses["hits"]>=guesses["threshold"]),
                 verification=dict(second=second,calibration=calibrate.test(),
                                   invalid_copies_rejected=checks.negatives(rows,locks),
                                   inputs={k:sha256((ROOT/k).read_bytes()).hexdigest()
                                           for k in ["PLAN.md","moves.jsonl","locks.jsonl"]},
                                   details_sha256=sha256(compact(details).encode()).hexdigest()))
    return summary,details


def main():
    if sys.argv[1:] not in ([],["--details"]):
        raise SystemExit("usage: replay.py [--details]")
    summary,details=compute()
    expected=json.loads((ROOT/"summary.json").read_text(encoding="utf-8"))
    if compact(summary)!=compact(expected):
        keys=sorted(k for k in set(expected)|set(summary) if compact(summary.get(k))!=compact(expected.get(k)))
        raise SystemExit("Derived values differ from summary.json: "+", ".join(keys))
    if sys.argv[1:]:
        print(json.dumps(details,ensure_ascii=False,indent=2))
    else:
        print("VERIFIED",summary["status"],summary["returned"],summary["sealed"])
        print(summary["finding"])
        print("Rejected invalid copies:",len(summary["verification"]["invalid_copies_rejected"]))


if __name__=="__main__":
    main()
