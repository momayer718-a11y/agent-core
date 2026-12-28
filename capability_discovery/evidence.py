"""How much of a tool's behavior is identifiable from a price intervention?"""

import json
from collections import Counter
from itertools import product

from . import desk, handoff, oracle, passes, trace


def compare(room, start):
    names = start["items"]
    table = oracle.labels(desk.issued(start, desk.scenes()))
    codes = [handoff.route(room, kind) for kind in (desk.LEGACY, desk.NEW)]
    result = Counter()
    separating = []
    for values in product((1, 2, 3), repeat=len(names)):
        body = {**start, "fees": list(values)}
        a, b = (room.call(code, body) for code in codes)
        old, new = (oracle.measure(names, table, values, ans["tree"]) for ans in (a, b))
        if (
            old != a["worst"]
            or new != b["worst"]
            or new != oracle.minimum(table, values)
        ):
            raise AssertionError("changed binding or cost")
        changes = sum(x != y for x, y in zip(start["fees"], values, strict=True))
        result["grid"] += 1
        result["identical"] += a == b
        result["different_but_tied"] += a != b and old == new
        result["suboptimal_original"] += old > new
        result["single_change"] += changes == 1
        result["revealing_single_change"] += changes == 1 and old > new
        if old > new:
            separating.append((changes, values, old, new))
    if separating:
        n, fees, before, after = min(separating)
        witness = {"fields": n, "fees": list(fees), "original": before, "new": after}
    else:
        witness = None
    return {**result, "first_minimal_witness": witness}


def study():
    with trace.rooms() as hosts:
        basic = passes.envelope(desk.development())
        return {
            site: compare(hosts["fern"], {**basic, "desk": site})
            for site in ("red", "blue")
        }


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, sort_keys=True))
