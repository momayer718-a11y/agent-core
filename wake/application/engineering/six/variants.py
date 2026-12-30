"""Second choice and its outcome inversion, using only returned local job records."""

from rules import envelope, habit, opportunity


def _decide(past, invert):
    index = opportunity(past)
    choice = habit(past)
    if index is None:
        return choice
    gap, ready, spent = past[index]
    if ready is not True or spent is None:
        return choice
    # A later receipt cannot revise what was known on the next arrival.
    if index+1 < len(past) and not past[index+1][1]:
        return choice
    if (spent == 1) != invert:
        return 0
    return choice


def guard(past):
    return _decide(past, False)


def flip(past):
    return _decide(past, True)


VERSIONS = {"single": envelope, "guard": guard, "flip": flip}
