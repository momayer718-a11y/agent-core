from copy import deepcopy
import json
from afterlight.test_afterlight import fixture
from afterlight import verify, world


def measure():
    h = fixture(1)
    rows = dict(size=len(h), same=fixture(1) == h,
                maxed=verify.audit(1, h)["maxed"])
    key = next(k for k, x in h.items() if world.phase(x["case"]["gen"]) == 2)
    for case in ("missing", "field", "transfer", "score", "log"):
        copy = deepcopy(h)
        r = copy[key]
        if case == "missing":
            del copy[key]
        elif case == "field":
            r["case"]["view"]["dust"][0] += 1
        elif case == "transfer":
            r["case"]["incident"] += 1
        elif case == "score":
            r["answer"]["score"] += 1
        else:
            r["info"]["end"] = "u" if r["info"]["end"] == "i" else "i"
        try:
            verify.audit(1, copy)
            rows[case] = "accepted"
        except ValueError as exc:
            rows[case] = str(exc)
        if case == "log":
            rows["derived_equal"] = world.derive(r["case"], r["info"]) == r
    return rows


if __name__ == "__main__":
    print(json.dumps(measure()))
