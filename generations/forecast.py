"""Evaluate the workshop's own sampler on paired, unseen orders outside the live world."""

import ast
import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from agent_core import sha
from rehearsal.intake import STATIONS

from . import counterfactual, oracle, orders
from .lineage import identity, serialized, source
from .record import load
from .replay import document

ARCHIVE = (
    "f5_combined.json",
    "h2_all7.json",
    "b3_issue8.json",
    "q5_combined.json",
    "j2_issue10.json",
    "r8_all.json",
    "x6_issue12.json",
)
DESK = orders.PAIR[1]
MINE = "issue13_oak_bay_fir.json"
OTHER = "issue13_ash_elm.json"
SIZES = (1, 16, 128)
SEEDS = range(60000, 60256)


def materials(*, local_only=False):
    """Recover byte-exact historical data, including the sampling order of the rows."""
    baseline = load("missing11")
    mine = orders.seat(document(baseline), DESK)
    inputs = {MINE: serialized(mine)}
    for n, filename in enumerate(ARCHIVE, 4):
        r = load(f"stage{n}")
        data = orders.seat(document(r), STATIONS)
        if n in (4, 5, 9):
            data["my_sites"] = [name for group in orders.PAIR for name in sorted(group)]
        raw = serialized(data)
        if n == 5:
            data = json.loads(raw)
            data["orders"] = {
                k: v
                for group in orders.PAIR
                for k, v in data["orders"].items()
                if v["site"] in group
            }
            raw = (json.dumps(data) + "\n").encode()
        if n == 9:
            raw = raw.rstrip(b"\n")
        if identity(raw) != r["files"][filename]:
            raise AssertionError(filename)
        inputs[filename] = raw
    for name, raw in inputs.items():
        if identity(raw) != baseline["files"][name]:
            raise AssertionError(f"workshop bytes changed for {name}")
    if local_only:
        # Same draw count, random seed and sample population size. Repeat the
        # visible orders without ever drawing a hidden option.
        own = list(mine["orders"].values())
        i = 0
        for name in ARCHIVE:
            data = json.loads(inputs[name])
            for key in data["orders"]:
                data["orders"][key] = own[i % len(own)]
                i += 1
            inputs[name] = serialized(data)
    return inputs


def execute(inputs, count, *, arrived=False):
    with TemporaryDirectory() as td:
        home = Path(td)
        (home / "sampler.py").write_bytes(source("t4_robust.py"))
        for filename in (MINE, *ARCHIVE):
            (home / filename).write_bytes(inputs[filename])
        if arrived:
            (home / OTHER).touch()
        result = subprocess.run(
            [sys.executable, "-I", "-B", "sampler.py", str(count)],
            cwd=td,
            timeout=180,
            capture_output=True,
            check=True,
        )
        return result.stdout


def estimate(inputs, count):
    rows = execute(inputs, count).decode().splitlines()
    choices = {}
    for row in rows[-11:]:
        chance, _, mean, details = row.split(" ", 3)
        own, plan, _ = ast.literal_eval(details)
        choices[float(chance)] = (own, plan, float(mean))
    if len(choices) != 11:
        raise AssertionError("unexpected decision curve")
    return float(rows[0].split()[-1]), choices


def scenarios(inputs, count):
    """Rebuild the sampler's draws for an independent arithmetic check."""
    rng = Random(131313)
    pool = [
        v
        for filename in ARCHIVE
        for v in json.loads(inputs[filename])["orders"].values()
    ]
    view = json.loads(inputs[MINE])
    unknown = sorted(
        {key for a, b, _ in view["links"] for key in (a, b)} - set(view["orders"])
    )
    for _ in range(count):
        drawn = rng.sample(pool, len(unknown))
        # The script samples modes. The site of a missing order is still foreign.
        hidden = {k: {**d, "site": "ash"} for k, d in zip(unknown, drawn, strict=True)}
        yield dict(view, orders={**view["orders"], **hidden})


def policies():
    real = materials()
    exit_text = execute(real, 1, arrived=True)
    if identity(exit_text) != load("missing11")["files"]["t4_robust_result.txt"]:
        raise AssertionError("arrival path changed")
    mine = json.loads(real[MINE])
    single = counterfactual.restricted(mine, DESK)
    plans = {"immediate": oracle.best(single)[1]}
    calibration = {}
    for prefix, inputs in (("history", real), ("local", materials(local_only=True))):
        for count in SIZES:
            label = f"{prefix}_{count}"
            predicted, curve = estimate(inputs, count)
            if (
                curve[0][0] != oracle.evaluate(single, plans["immediate"])
                or curve[0][1] != plans["immediate"]
            ):
                raise AssertionError("the immediate optimum is not unique as expected")
            own, plan, forecast = curve[1]
            if own != oracle.evaluate(single, plan):
                raise AssertionError("wrong own-seat score")
            plans[label] = plan
            if count == 16:
                drawn = list(scenarios(inputs, count))
                future = sum(oracle.best(d)[0] for d in drawn) / count
                fixed = (
                    sum(counterfactual.response(d, DESK, plan) for d in drawn) / count
                )
                if predicted != future or abs(forecast - fixed) > 0.05001:
                    raise AssertionError("sampler arithmetic")
                calibration[prefix] = [predicted, fixed]
    return plans, calibration


def hidden_orders(doc, seed, *, pressure):
    generated = orders.build(seed, 18, {}, linked=True, version=13)
    result = deepcopy(doc)
    for key, row in result["orders"].items():
        if row["site"] in DESK:
            continue
        row["modes"] = generated["orders"][key]["modes"]
        if pressure:
            for m in row["modes"].values():
                m["use"]["hours"] = max(2, m["use"].get("hours", 0))
    if orders.seat(result, DESK) != orders.seat(doc, DESK):
        raise AssertionError("the visible input changed")
    return result


def evaluate(doc, policies):
    scores = {}
    for partial in policies.values():
        key = tuple(sorted(partial.items()))
        if key not in scores:
            scores[key] = counterfactual.response(doc, DESK, partial)
    values = {n: scores[tuple(sorted(p.items()))] for n, p in policies.items()}
    values["informed"] = oracle.best(doc)[0]
    if max(values.values()) != values["informed"]:
        raise AssertionError("above the global optimum")
    return values


def summarize(rows):
    result = {}
    for name in rows[0]:
        delta = [r[name] - r["immediate"] for r in rows]
        gaps = [r["informed"] - r[name] for r in rows]
        result[name] = {
            "mean": round(sum(r[name] for r in rows) / len(rows), 3),
            "wins": sum(d > 0 for d in delta),
            "ties": delta.count(0),
            "losses": sum(d < 0 for d in delta),
            "worst_gap": max(gaps),
            "mean_gap": round(sum(gaps) / len(gaps), 3),
        }
    return {"n": len(rows), "by_policy": result, "scores": sha(rows)}


def report():
    plans, calibration = policies()
    doc = document(load("missing11"))
    real = evaluate(doc, plans)
    single = counterfactual.restricted(doc, DESK)
    absent = {k: oracle.evaluate(single, v) for k, v in plans.items()}
    report = {
        "plans": plans,
        "draw_check": calibration,
        "observed_orders_if_locked": real,
        "partial_only": absent,
    }
    for key, pressure in (("new", False), ("pressure", True)):
        rows = [
            evaluate(hidden_orders(doc, s, pressure=pressure), plans) for s in SEEDS
        ]
        report[key] = summarize(rows)
    return report


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
