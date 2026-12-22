"""Oracle for the new upfront decision, plus interventions on its sources."""

from copy import deepcopy
from random import Random

from agent_core import Halt

from . import desk, oracle


def trials(size=96):
    rng = Random(251223)
    for i, base in enumerate(oracle.cohort(size, 71833)):
        site = f"project-{i}"
        cards = [
            {
                "upfront": rng.randint(0, 4),
                "fees": [rng.randint(1, 7) for _ in base["items"]],
            }
            for _ in range(i % 4)
        ]
        data = {k: base[k] for k in ("items", "start", "sites", "locked")}
        yield (
            {site: data},
            {
                "desk": site,
                "offers": base["offers"],
                "items": base["items"],
                "fees": base["fees"],
                "passes": cards,
            },
        )


def envelope(job):
    return {k: job[k] for k in desk.FIELDS}


def plans(job):
    return [(0, job["fees"])] + [(opt["upfront"], opt["fees"]) for opt in job["passes"]]


def optimal(job, table):
    return min(
        (up + oracle.minimum(table, fees), i - 1)
        for i, (up, fees) in enumerate(plans(job))
    )


def validate(job, table, result):
    if (
        type(result) is not dict
        or set(result) != {"choice", "worst", "tree"}
        or type(result["choice"]) is not int
        or type(result["worst"]) is not int
        or (result["worst"], result["choice"]) != optimal(job, table)
    ):
        return False
    up, fees = plans(job)[result["choice"] + 1]
    try:
        return (
            up + oracle.measure(job["items"], table, fees, result["tree"])
            == result["worst"]
        )
    except ValueError:
        return False


def lookup(tree, names, row):
    while "ask" in tree:
        answer = str(row[names.index(tree["ask"])])
        tree = tree["branches"][answer]
    return tuple(tree["cancel"])


def recode(names, table):
    """Equivalent observations. Ask the last available useful column first."""
    if len(set(table.values())) == 1:
        return {"cancel": list(next(iter(table.values())))}
    col = next(j for j in reversed(range(len(names))) if len({r[j] for r in table}) > 1)
    return {
        "ask": names[col],
        "branches": {
            str(x): recode(names, {r: y for r, y in table.items() if r[col] == x})
            for x in sorted({r[col] for r in table})
        },
    }


def perturb(data, result, mode):
    if mode == "reported":
        result["worst"] += 100000
    elif mode == "order":
        table = {
            tuple(r): lookup(result["tree"], data["items"], r) for r in data["offers"]
        }
        result["tree"] = recode(data["items"], table)
        result["worst"] = desk.meter(result["tree"], data["items"], data["fees"])
    elif mode == "label":
        node = result["tree"]
        while "ask" in node:
            node = next(iter(node["branches"].values()))
        node["cancel"] = sorted(set(node["cancel"]) ^ {data["items"][0]})
    else:
        raise ValueError("unknown perturbation")
    return result


def execute(method, job, room):
    """Do not expose the site to the author. Cache responses only inside this job."""
    log = []

    def call(code, body):
        result = room.call(code, body)
        log.append((code, deepcopy(body), deepcopy(result)))
        return result

    output = method.solve(deepcopy(job), call)
    return output, log


def intervention(method, job, log, mode):
    """Controlled replay only, without installing a modified dependency."""
    replay = iter(log)

    def call(code, body):
        if mode == "unavailable":
            raise Halt("missing")
        try:
            previous, before, result = next(replay)
        except StopIteration as exc:
            raise Halt("additional call") from exc
        if code != previous or before != body:
            raise Halt("different call")
        return perturb(body, deepcopy(result), mode)

    return method.solve(deepcopy(job), call)


def fee_control(job, room, code):
    """Blindly retain the cheapest reported tree, including upfront fees."""
    options = []
    for idx, (up, fees) in enumerate(plans(job)):
        submitted = {**envelope(job), "fees": fees}
        result = room.call(code, submitted)
        options.append((up + result["worst"], idx - 1, result["tree"]))
    price, choice, tree = min(options)
    return {"choice": choice, "worst": price, "tree": tree}


def fixture():
    j = desk.development()
    j["fees"] = [7, 5, 20, 1]
    j["passes"] = [{"upfront": 2, "fees": [1] * 4}]
    return j
