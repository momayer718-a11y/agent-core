"""Third development check before releasing either version for evaluation."""

from first import record_once
from rules import cautious, relaxed
from second import treatment
from world import development


VERSIONS = dict(cautious=cautious, relaxed=relaxed)


def third():
    return treatment("step", VERSIONS, development(), 80)


if __name__ == "__main__":
    record_once(third())
