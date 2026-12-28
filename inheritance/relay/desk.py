"""Offline, host-owned development desk for a new author. Preinstalled local code only."""

from dataclasses import asdict, replace

from agent_core import Halt, sha

from .live import Permit, execute
from .paths import twins


def consult(lib, key, prices, site="red", worker="new-planner"):
    if site not in ("red", "blue"):
        raise Halt("outside the experiment")
    base = twins()[int(site == "blue")]
    if (
        type(prices) is not dict
        or set(prices) != set(base.goal.items)
        or any(type(x) is not int or not 1 <= x <= 100 for x in prices.values())
    ):
        raise Halt("expected four integer prices, 1 through 100")
    goal = replace(base.goal, values=tuple(prices[x] for x in base.goal.items))
    scene = replace(base, goal=goal)
    permit = Permit(worker, sha(asdict(scene)), key, "schedule")
    batch = "price-" + sha(asdict(permit))[:48]
    return execute(
        lib,
        batch,
        worker,
        scene,
        key,
        "schedule",
        lambda name: permit if name == worker else None,
    )
