"""Two independent local handoffs using fixed, public synthetic work."""

from pathlib import Path
from tempfile import TemporaryDirectory

from .balance import describe
from .balancebook import extend_balance, inspect_balance, open_balance
from .guard import advice


def example():
    """The eight-job serial example: both parties improve, two individual jobs get worse."""
    seq = [
        ("A", 0, 1),
        ("B", 1, 4),
        ("A", 2, 5),
        ("B", 3, 1),
        ("B", 5, 5),
        ("A", 6, 1),
        ("A", 8, 4),
        ("B", 9, 4),
    ]
    jobs = {f"q{i}": [s, a, n, 5] for i, (s, a, n) in enumerate(seq, 1)}
    events = []
    for arm in ("base", "trial"):
        offers = [
            (a + 2 * int(arm == "trial" and n >= 5), k, n) for k, (_, a, n, _) in jobs.items()
        ]
        end = 0
        for sent, k, n in sorted(offers):
            begin = max(sent, end)
            end = begin + n
            seen = 27 if arm == "trial" and k == "q5" else end
            events.append({"arm": arm, "id": k, "times": [sent, begin, end], "seen": seen})
    return {"capacity": 1, "jobs": jobs, "events": sorted(events, key=lambda e: e["seen"])}


def demo(as_json=False):
    case = example()
    events = case.pop("events")
    with TemporaryDirectory() as root:
        path = Path(root) / "example"
        launch = open_balance(path, case)
        early = extend_balance(path, launch["checkpoint"], events[:-1], 26)
        late = extend_balance(path, early["checkpoint"], events[-1:], 28)
        first = inspect_balance(path, check=early["checkpoint"], cut=26)
        final = inspect_balance(path, check=late["checkpoint"], focus="q5")
    if as_json:
        return advice(early=first["view"], late=final["view"], cuts=final["cuts"])
    return "\n".join(
        [
            "八件工作，先递交先开工。两边各把一件长活晚交两拍。",
            describe(first["view"]),
            "",
            "补回最后一份通知后",
            describe(final["view"]),
            "每一方都少用四拍，q3 和 q5 却各慢了一拍。",
        ]
    )
