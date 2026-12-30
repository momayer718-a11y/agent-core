"""Third development check before the separate held schedules."""

from first import evaluate, save_once
from forks import forks
from peak import PairPeak, Peak
from rig import DEV_PATHS, development


COMPETITION = dict(peak=Peak, limited=PairPeak)


def third():
    result = evaluate("contest", development(), DEV_PATHS, 80, COMPETITION)
    result.update(forks("contest", development(), DEV_PATHS, 80))
    return result


if __name__ == "__main__":
    save_once(third())
