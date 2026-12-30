"""New ordinary calendars. Reuse the unchanged observer protocol and score."""

from itertools import product

from freeze import calibration
from motors import Motion, mixed
from plant import Case, REPORTS, WORLDS
from run_grid import build, checked


GROUPS = tuple(a + "." + b for a in ("early", "sync", "late")
               for b in ("single", "echo", "aligned", "solo")
               if (a, b) != ("sync", "aligned"))


def second_grid():
    for world, lengths in WORLDS.items():
        for d, wait, motor, neighbor, name, link, report in product(
                lengths, (0, 18, 28), ("normal", "pause"), GROUPS,
                "ab", ("direct", "bypass"), REPORTS):
            yield Case(world, d, 68, wait, int(wait > 0), motor, neighbor, name, link, report)


def work(c, t):
    g = c.gap
    busy = c.rush and g + c.wait <= t < g + c.wait + 8
    first, second = c.neighbor.split(".")
    shift = {"early": -4, "sync": 0, "late": 4}[first]
    missed = t == g or (second != "single" and t == g + 12)
    other = (t == g + shift or (second == "echo" and t == g + 12 + shift)
             or (second == "aligned" and t == g + 12))
    regular = t % 4 == 0
    stroke = t % 4 != 2 and not (c.drive == "pause" and t == g + 1)
    return int(busy or (regular and not missed)), int(busy or (regular and not other)), int(stroke)


def seal():
    school, frozen = calibration(mixed)
    checked(school.manifest()["rules"] == ["t1", "t5", "t9", "m1", "m4", "m7"],
            "old motor aliases")
    rule = Motion(2)
    y = (1, 1, 0, 1, 1)
    clock = (1, 1, 2, 3, 3)
    checked([rule.expected(y, clock, t) for t in range(len(y))]
            == [None, 0, None, 2, 0], "coincident return")
    checked(rule.active(y, clock) == 2, "coincident dispatch")
    return frozen


def compare():
    fixed = build("ticks", second_grid, work, 119)
    joint = build("joint", second_grid, work, 119, "motors.py")
    for file in ("flows.csv", "arrival.csv"):
        checked(fixed["ticks_" + file] == joint["joint_" + file], "different work")
    return fixed | joint


if __name__ == "__main__":
    print(seal(), end="")
