"""Seal ordinary calibration and a small hand-constructed scoring example."""

import json

from learning import Note, School, ticks
from plant import CAPACITY, START, WORLDS, Case, clockwork, warm
from run_grid import checked, encode, trace


def calibration(family=ticks):
    archive = []
    for world, lengths in WORLDS.items():
        for distance in lengths:
            # The calendar is only evaluated through the old record.
            c = Case(world, distance, 144, 0, 0, "normal", "sync", "a", "direct", "live")
            _, old = warm(c, clockwork)
            archive.append(old)
    checked(all(old == archive[0] for old in archive), "distinct archives")
    expected = [(1, 1, 1, 0, 0), (0, 0, 1, 1, 1), (0, 0, 0, 0, 0), (0, 0, 1, 0, 0)]
    checked(archive[0] == expected * (START // 4), "unexpected old record")
    school = School(archive[0], CAPACITY, family)
    data = school.manifest()
    data.update(old=encode(archive[0]), slots=CAPACITY)
    return school, json.dumps(data, indent=2, sort_keys=True) + "\n"


def exercise():
    school, _ = calibration()
    checked(school.manifest()["rules"] == ["t1", "t5", "t9"], "old aliases")
    # A deliberately inconsistent three-tick history for accounting only.
    case = Case("belt", 9, 144, 0, 0, "normal", "sync", "b", "direct", "live")
    rows = [(0, 0, 1, 0, 0), (0, 0, 1, 0, 1), (1, 0, 0, 0, 0)]
    state = school.initial
    logs = [school.note(state)]
    for e, (_, y, u, a, b) in enumerate(rows, START):
        state = school.add(state, (y, u, e, a, b))
        logs.append(school.note(state))
    checked(logs[2] == Note(1, 1, 6, 7, 6, 0, "-a-bb"), "example note")
    stats, scores = trace(case, rows, logs, "b", 50, school.manifest()["rules"])
    checked(stats[:4] == (50, 49, 49, 49), "example times")
    checked(scores[1][1:5] == ("a", 0, 1, 0), "wrong phase was lost")
    checked(scores[3][1:5] == ("b", 1, 0, 0) and scores[3][11] == 1, "last mover")
    checked(scores[0][4] == 1 and scores[0][-2] == 1, "abstention or miss")
    blank = school.add(school.initial, (0, 1))
    blank = school.add(blank, (0, 1))
    checked(blank.exact == (7, 7), "missing report counted as zero")


if __name__ == "__main__":
    exercise()
    print(calibration()[1], end="")
