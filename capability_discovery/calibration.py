"""Offline calibration challenge. Keep development labels out of the test API."""

import json
from pathlib import Path
from random import Random

from .viewpoint.world import ACTIONS, CHALLENGE, FIT, Rig, cards


def samples(rig, split, rng, *, coupled=False):
    observations = []
    for card in cards(split):
        if coupled and card.inks[0] != card.inks[1]:
            continue
        frame = dict(zip(ACTIONS, rig.measure(card, ACTIONS), strict=True))
        for goal in (0, 1):
            observations.append(
                (
                    {"cue": rig.front(card)[0], "goal": goal, "frame": dict(frame)},
                    card.truth(goal),
                )
            )
    rng.shuffle(observations)
    return observations


def batch(old, current, seed, limit, *, coupled=False):
    rng = Random(seed)
    history = [{**x, "label": y} for x, y in samples(old, FIT, rng, coupled=coupled)]
    pool, truth = zip(*samples(current, CHALLENGE, rng), strict=True)
    return {"history": history, "pool": list(pool), "limit": limit}, list(truth)


def example(directory):
    rig = Rig.shuffled(7183)
    data, truth = batch(rig, rig, 443, 8, coupled=True)
    for name, value in [("sample", data), ("truth", truth)]:
        Path(directory, name + ".json").write_text(
            json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8"
        )
