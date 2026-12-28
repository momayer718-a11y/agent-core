"""Host baselines and failures outside the named-action search space."""
from pathlib import Path
from tempfile import TemporaryDirectory
from experiment import load, pack, play
from measure import metrics, totals
from station import execute, histories, require

ARMS = {"baseline": ("tx", "key", "blind", "hold", "guess"),
        "edge": ("route", "cut", "drop", "late")}


def command(arm, floor):
    if arm in ("tx", "key", "blind"):
        return "RRR"
    if arm == "hold":
        return "???"
    if arm == "guess":
        return "R" * floor.count("1") + "C" * floor.count("0")
    if arm in ("route", "cut"):
        return ">>>"
    raise ValueError("unknown arm")


def trial(base, arm, book, floor, tag_plans):
    if arm in ("drop", "late"):
        return play(base, "T", book, floor, tag_plans[floor]["10"], 10, arm)
    action = command(arm, floor)
    if action == ">>>":
        # The worker can only forward occupied slots. The host resolves addresses.
        wiring = book if arm == "route" else book.translate(str.maketrans("ABC", "BCA"))
        requests = "".join(wiring[i] for i in range(3) if floor[i] == "1")
    else:
        requests = "".join(c for c, a in zip("ABC", action, strict=True) if a == "R")
    receipts = execute(base, book, floor, arm, requests)
    return dict(book=book, floor=floor, budget=10, reads=[], decision=action,
                requests=requests, receipts=receipts,
                metrics=metrics([], action, requests, receipts))


def run_controls(base, label, tag_plans=None):
    seed = {"baseline": 307, "edge": 401}[label]
    order = histories(seed)
    arms = {arm: [trial(base, arm, p, mask, tag_plans) for p, mask in order]
            for arm in ARMS[label]}
    return dict(seed=seed, **arms)


if __name__ == "__main__":
    import sys
    label = sys.argv[1]
    plans = load("T")["plans"] if label == "edge" else None
    with TemporaryDirectory() as tmp:
        data = run_controls(Path(tmp), label, plans)
        require(len(list(Path(tmp).iterdir())) == 48 * len(ARMS[label]), "control count")
    sys.stdout.buffer.write(pack(data))
