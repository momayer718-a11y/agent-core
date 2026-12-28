"""Rebuild the finite experiment without a repository, network or private inputs."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from audit import HERE, STAGES, archive, audit, need, same
from calibrate import calibrate
from controls import run_controls
from experiment import pack, run_stage
from limit import proof
from reject import faults, refused


def pretty(data):
    return (json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()


def verify_file(filename, payload):
    need((HERE / filename).read_bytes() == payload, "altered archive: " + filename)


def replay_batch(label, fn, expected_count):
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        group = fn(folder)
        sites = list(folder.iterdir())
        need(len(sites) == expected_count, "physical count")
        need(all((p / "receiver").is_file() and (p / "local").is_file() for p in sites),
             "missing site")
    verify_file(label.lower() + ".json", pack(group))
    print(label, expected_count, "sites matched", flush=True)
    return group


def rebuild():
    need(hashlib.sha256((HERE / "PLAN.md").read_bytes()).hexdigest()
         == "299172f4c81c405c2fe5e6202a6e15e02c7ddfad3b162d9f3fe1c3268ee8b68b", "registration")
    stored = archive()
    reference = audit(stored)
    rejected = faults(stored)
    with TemporaryDirectory() as tmp:
        observations = calibrate(Path(tmp))
        need(len(list(Path(tmp).iterdir())) == 7, "calibration count")
    verify_file("calibration.json", pretty(observations))
    limits = proof()
    verify_file("limit.json", pretty(limits))
    fresh = {}
    prior = None
    for stage in STAGES:
        fresh[stage] = replay_batch(stage, lambda root: run_stage(root, stage, prior),
                                    48 if prior is None else 96)
        prior = fresh[stage]
    fresh["baseline"] = replay_batch("baseline", lambda root: run_controls(root, "baseline"), 240)
    fresh["edge"] = replay_batch("edge", lambda root: run_controls(root, "edge", fresh["T"]["plans"]), 192)
    results = audit(fresh)
    same(reference, results, "archived totals")
    main = [results[s]["main"]["resolved"] for s in STAGES]
    need(main == [48, 48, 48, 12] and results["baseline"]["guess"]["resolved"]
         == limits["3"]["best_forced"] == 24, "revisit prediction")
    return dict(
        status="complete", sample="application-v4", planned=0, returned=0, sealed=0,
        baseline_commit="002073076a96ceed5f3f1abe494dd7238e693d8f",
        preregistration="fa3d516572cd0b3cce03789818c97c7e462454de",
        scope="无实访。三单 48 种穷举历史，每个条件 48 批 144 单。16 个条件共 768 次合成现场执行。2112 条预算路径中含 192 次主预算执行，7 个校准现场另计。",
        program_scenarios=48, program_runs=768, calibration_sites=7,
        budget_paths=2112, certified_problems=352, rejected_inputs=rejected,
        results=results,
        named_limits={k: {f: d[f] for f in ("histories", "guaranteed", "best_forced")}
                      for k, d in limits.items()},
        finding="三类材料依次可用时各解 48/48 批，全部撤掉后具名补发只能保证 12/48，原格转送可解 48/48，错接后也降到 12/48。",
        question="没有稳定回执时，怎样独立验证原格仍送往原目的地，且旧写者不会再交付？",
        disposition="只支持受信本机合成回归。跨库未知交付不能仅凭空表、数量、标签或未经核实的路线自动重发。",
        replay="python3.14 -B wake/application/fourth/replay.py",
    )


def validate(summary):
    verify_file("summary.json", pretty(summary))
    altered = deepcopy(summary)
    altered["results"]["edge"]["cut"]["extra"] = 0
    refused("hidden damage", lambda: verify_file("summary.json", pretty(altered)), "altered archive")


if __name__ == "__main__":
    summary = rebuild()
    validate(summary)
    print(summary["finding"])
    print("OK: 352 certified problems, 768 sites, 9 corruptions and a changed summary rejected")
