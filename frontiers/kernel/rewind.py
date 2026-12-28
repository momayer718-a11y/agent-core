"""Compare cold, dependency re-evaluation and grouped request replay."""

from collections import Counter
from dataclasses import replace
from itertools import product
from tempfile import TemporaryDirectory

from agent_core import Store
from frontiers.kernel.lab import ALLOW, PROBES, RULES, Policy, drive, snapshot, verify
from frontiers.kernel.runtime import Kernel


def start(store, identifier, fast, values, policy):
    rules = dict(RULES, root=replace(RULES["root"], replay_prefix=fast))
    k = Kernel(
        store,
        identifier,
        rules,
        lambda n, p, a: verify(n, p, a, policy),
        policy=policy.key,
    )
    k.install(snapshot(**values), ALLOW, previous=0)
    return k


def study():
    totals = {}
    expected = {}
    with TemporaryDirectory() as root:
        store = Store(root)
        for gather in (False, True):
            policy = Policy(gather=gather)
            base = {}
            for i, bits in enumerate(product("01", repeat=len(PROBES))):
                k = start(
                    store,
                    f"cold-{gather}-{i}",
                    False,
                    dict(zip(PROBES, bits, strict=True)),
                    policy,
                )
                seq, status = drive(k, policy=policy)
                answer = status["proposal"]
                if (
                    status["state"] != "proposed"
                    or not answer
                    or expected.setdefault(bits, answer) != answer
                ):
                    raise AssertionError("grouping changed cold policy")
                base[bits] = (seq, answer)
            for fast in (False, True):
                stats = Counter()
                for i, bits in enumerate(base):
                    original = dict(zip(PROBES, bits, strict=True))
                    for change in (*PROBES, "all"):
                        source = {
                            k: str(1 - int(v)) if change in (k, "all") else v
                            for k, v in original.items()
                        }
                        run = start(
                            store,
                            f"{gather}-{fast}-{i}-{change}",
                            fast,
                            original,
                            policy,
                        )
                        before, first = drive(run, policy=policy)
                        if (before, first["proposal"]) != base[bits]:
                            raise AssertionError("initial execution drift")
                        run.install(snapshot(**source), ALLOW, previous=1)
                        seq, status = drive(run, policy=policy)
                        cold, answer = base[tuple(source.values())]
                        if (
                            status["held"]
                            or status["pending"]
                            or status["state"] != "proposed"
                            or status["proposal"] != answer
                            or status["used"] != len(before) + len(seq)
                        ):
                            raise AssertionError((original, change, status))
                        stats["pairs"] += 1
                        stats["cold"] += len(cold)
                        stats["cold_probes"] += len(cold) - cold.count("root")
                        stats["calls"] += len(seq)
                        stats["coordinator"] += seq.count("root")
                        stats["probes"] += len(seq) - seq.count("root")
                        stats["untouched"] += int(not seq)
                        stats["cost_" + change] += len(seq)
                key = ("grouped_" if gather else "") + ("prefix" if fast else "restart")
                totals[key] = dict(stats)
    return totals


if __name__ == "__main__":
    import json

    print(json.dumps(study(), indent=2))
