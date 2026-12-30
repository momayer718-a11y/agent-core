"""Frozen evaluation calendars. Execute only after publication and readback."""

from itertools import product

from first import observe, record_once
from respond import calendar
from second import treatment
from third import VERSIONS
from world import Scene


def population():
    for plant, wait, setup, p, lag in product(("heat", "plain", "light"), (4, 5),
                                             ((7, 2), (9, 3)), (6, 14, 15), (0, 24, 31)):
        for shift, early, carrier in product((0, 1, -3, wait + 1),
                                             (0, 1, wait - 2, wait - 1, wait, wait + 1), (0, 1)):
            yield Scene(16, 28, wait, setup[0], setup[1], p, lag, plant, shift, early, carrier)


def fourth():
    evidence = observe("field", population(), 5184)
    evidence.update(treatment("checked", dict(calendar=calendar, **VERSIONS), population(), 5184))
    return evidence


if __name__ == "__main__":
    record_once(fourth())
