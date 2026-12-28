"""Isolated matched worlds. No verdict table is passed to a submitter."""
import argparse
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory, mkdtemp
from rig import ensure, writer
from trial import run

SEEDS = {"dev": (17, 43, 97), "hold": (137, 211, 307), "edge": (137, 211, 307)}
ACTIONS = {
    "dev": """
normal - - - - -
before_peer peer - - - -
after_peer - peer - - -
before_edit edit - - - -
after_edit - edit - - -
before_off off - - - -
after_off - off - - -
restore - off+on - - -
unrelated - other - - -
replay - - lost - retry
confirm - - lost - query
rollback - - abort - retry
""",
    "hold": """
early_restore off+on - - - -
across off on - - -
twice noise off+on+off - - -
replace other edit - - -
two_targets other peer - - -
noise_only noise other - - -
post_revoke - - - off -
lost_revoked - - lost off retry
no_query - - lost off blind
cancelled - - abort off retry
taken - - abort peer retry
replaced - - abort edit retry
""",
    "edge": """
detached - - external - retry
detached_hold - - external - blind
shared_error - - wrong - -
""",
}


def schedule(group):
    for seed in SEEDS[group]:
        rng = random.Random(seed)
        specs = ACTIONS[group].strip().splitlines()
        rng.shuffle(specs)
        for line in specs:
            case, *actions = line.split()
            tokens = [f"w{rng.randrange(1000)}" for _ in range(rng.randint(2, 12))]
            initial = [rng.randint(1, 100), len(tokens), rng.randint(1, 100)]
            methods = ["old", "split", "tx"]
            rng.shuffle(methods)
            for method in methods:
                yield seed, case, " ".join(tokens), initial, actions, method


def batch(base, group):
    rows = []
    with writer() as request:
        for seed, case, text, initial, actions, method in schedule(group):
            root = Path(mkdtemp(dir=base))
            row = run(root, method, initial, actions, request)
            row.update(seed=seed, case=case, text=text)
            rows.append(row)
            (root / "record.json").write_text(json.dumps(row, sort_keys=True), encoding="utf-8")
    ensure(len(rows) == (27 if group == "edge" else 108), "incomplete group")
    return rows


def encode(rows):
    return "".join(json.dumps(row, separators=(",", ":"), sort_keys=True) + "\n" for row in rows)


if __name__ == "__main__":
    import sys
    parser = argparse.ArgumentParser()
    parser.add_argument("group", choices=SEEDS)
    parser.add_argument("--keep", action="store_true", help="retain private temporary scenes")
    args = parser.parse_args()
    if args.keep:
        base = Path(mkdtemp())
        print(base, file=sys.stderr)
        rows = batch(base, args.group)
    else:
        with TemporaryDirectory() as tmp:
            rows = batch(Path(tmp), args.group)
    sys.stdout.write(encode(rows))
