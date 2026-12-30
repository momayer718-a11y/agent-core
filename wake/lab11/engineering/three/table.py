"""Generate a normal history and give only visible records to the learner."""

import json

from line import SITES, ordinary
from policy import learn


def build():
    return {site: learn(list(ordinary(site))) for site in SITES}


if __name__ == "__main__":
    print(json.dumps(build(), indent=2, sort_keys=True))
