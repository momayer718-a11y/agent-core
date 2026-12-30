"""Construct one matched block of real executions for each fixed calendar."""

import itertools

import machine
from localrule import recent

DEVICES = ("later", "inline", "queue")
ORIGINAL = {"recent": recent}


def development():
    words = ["".join(p)*4 for p in itertools.product("01", repeat=3)]
    for env, a, b, perm in itertools.product(DEVICES, words, words, ("01", "10")):
        yield [env, a, b, perm*6]


def shift(words):
    result = []
    for word in words[:2]:
        original = [int(c)//3 for c in word]
        shifted = [0, original[-1], *original[1:-1]]
        machine.CHECK.assertEqual(original[0], 0)
        machine.CHECK.assertEqual(sum(original), sum(shifted))
        result.append(shifted)
    return result


def run_block(db, workers, case, versions):
    def perform(fn, mode, **kwargs):
        return machine.play(db, workers, case, fn, mode, **kwargs)

    arms = {"now": perform(None, "immediate")[0], "fixed": perform(None, "fixed")[0]}
    changes = {}
    for label, rule in versions.items():
        normal, first = perform(rule, "local")
        arms[label] = normal
        arms[label+"_erase"] = perform(rule, "erase")[0]
        machine.CHECK.assertEqual(arms["now"][:3], arms[label+"_erase"][:3])
        arms[label+"_mismatch"] = perform(rule, "mismatch")[0]
        arms[label+"_rotate"] = perform(None, "rotate", schedules=shift(normal))[0]
        edit = None
        if first is not None:
            side, decision, earlier = first
            machine.CHECK.assertLess(earlier, decision)
            source = 8*earlier + int(case[side+1][earlier])
            fast = machine.solo(db, workers, side, source)
            edit = [side, decision, earlier, fast]
        changes[label] = edit
        arms[label+"_replace"] = perform(rule, "local", replace=edit)[0]
    return {"case": case, "arms": arms, "edits": changes}


def measure(cases, versions=ORIGINAL, progress=None):
    records = []
    with machine.workplace() as (db, workers):
        for case in cases:
            records.append(run_block(db, workers, case, versions))
            if progress:
                progress(len(records))
    return records
