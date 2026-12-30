"""Second development pass on the same supply schedules."""

from channels import Complete, Coupled, Current, Permanent, Repeat
from first import evaluate, save_once
from rig import DEV_PATHS, development


RULES = dict(coupled=Coupled, complete=Complete, repeat=Repeat,
             current=Current, permanent=Permanent)


def second():
    return evaluate("sums", development(), DEV_PATHS, 80, RULES)


if __name__ == "__main__":
    save_once(second())
