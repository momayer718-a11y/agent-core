"""An independent finite check. Does not import the controller or the learner."""

from collections import defaultdict
from itertools import product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def check(ok, what):
    if not ok:
        raise ValueError(what)


def stream(word, kind, n):
    # Bits are the actual inputs, responses are derived from the full word.
    if kind == "lag":
        return [x ^ y for x, y in zip(word, (0,) * n + word)]
    level = 0
    result = []
    for bit in word:
        change = level > 0 if bit else level < n
        level += int(change) * (1 - 2 * bit)
        result.append(int(change))
    return result


def observe(word, kind, n, mode):
    answers = stream(word, kind, n)
    visible = list(zip(word[:-1], answers[:-1], strict=True))
    if mode == "last_reply":
        visible[-1] = (visible[-1][0], None)
    if mode == "fourth_step":
        visible[3] = (None, None)
    return (tuple(visible), word[-1]), answers[-1]


def independent(rows):
    words = list(product(range(2), repeat=9))
    check(len(rows) == 14, "incomplete configurations")
    for family in ("lag", "bin"):
        for mask in ("complete", "last_reply", "fourth_step"):
            # Enumerate every possible transcript before deciding if a reply is forced.
            complete = defaultdict(set)
            for n in (1, 2, 4):
                for w in words:
                    k, y = observe(w, family, n, mask)
                    complete[k].add(y)
            for label, conditions in rows.items():
                if not label.startswith(family):
                    continue
                check(
                    set(conditions) == {"complete", "last_reply", "fourth_step"},
                    "missing masks",
                )
                n = int(label[-1])
                counts = conditions[mask]
                right = 0
                for word in words:
                    key, target = observe(word, family, n, mask)
                    check(target in complete[key], "true response excluded")
                    right += len(complete[key]) == 1
                check(
                    counts["known_family"]
                    == {"right": right, "wrong": 0, "held": len(words) - right},
                    label,
                )
                for method in ("suffix", "known_family", "both", "selected", "old_only_guard"):
                    data = counts[method]
                    check(
                        sum(data.values()) == len(words) and min(data.values()) >= 0, "counts"
                    )
                    check(
                        (counts["first_wrong"][method] is None) == (data["wrong"] == 0),
                        "wrong witness",
                    )
                check(
                    counts["both"]["wrong"] == 0
                    and counts["both"]["right"] <= min(right, counts["suffix"]["right"]),
                    "guard",
                )


def main():
    result = json.loads((HERE / "transfer.json").read_bytes())
    twins = result["counterexample"]
    for w in twins["training"] + ["aa"]:
        bits = tuple(int(c == "b") for c in w)
        check(stream(bits, "bin", 2) == stream(bits, "bin", 3), "not identical")
    check(
        twins["actual"] == twins["possible"] == ["x", "y"]
        and twins["combined"] is None
        and twins["learned"]["output"] == "y",
        "twins",
    )
    check([stream((0, 0, 0), "bin", n)[-1] for n in (2, 3)] == [0, 1], "no counterexample")
    settings = result["settings"]
    fixed = {"lag", "bin"}
    check(
        set(settings)
        == {
            f"{kind}{x}_to_{y}"
            for kind in fixed
            for x, y in [(1, 1), (2, 2), (4, 4), (1, 2), (2, 1), (2, 4), (4, 2)]
        },
        "conditions",
    )
    independent(settings)
    study = json.loads((HERE / "counts.json").read_bytes())["settings"]
    check(set(study) == {kind + str(n) for kind in fixed for n in (1, 2, 4, 6)}, "held sizes")
    for name, case in study.items():
        for method in ("carried", "majority", "no_prefix", "rotated", "hidden_flip"):
            check(sum(case[method].values()) == 4096, "held denominator")
        check(
            sum(case["matched_majority"].values()) + case["carried"]["held"] == 4096, "matched"
        )
        check(
            case["no_prefix"]["held"]
            == case["renamed_equal"]
            == case["unknown_symbol_held"]
            == 4096,
            "controls",
        )
        check(
            case["carried"]["wrong"] == case["hidden_flip"]["right"]
            and case["carried"]["right"] == case["hidden_flip"]["wrong"],
            "hidden substitution",
        )
    print(
        "Independent enumeration agrees for 42 conditions. The two capacities have identical histories and different replies."
    )


if __name__ == "__main__":
    main()
