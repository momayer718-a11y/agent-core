"""Child reads observations by depth and recovers the earlier votes itself."""

from copy import deepcopy
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cart import maker
from reader import Reader
from scope import Search, LOCAL


def make(family, method):
    if family == "return":
        return maker(method)
    if family == "adapt" and method in LOCAL:
        return Search(method)
    return Reader(method)


def start():
    def read():
        return json.loads(sys.stdin.readline())

    while header := read():
        family, rule = header
        saved = []
        while batch := read():
            final = {obs[0]: j for j, obs in enumerate(batch)}
            children = []
            for j, (prior, elapsed, *values) in enumerate(batch):
                if prior < 0:
                    if saved or elapsed != -1:
                        raise ValueError("new sequence")
                    agent = make(family, rule)
                else:
                    agent, x, wait = saved[prior]
                    if j != final[prior]:
                        agent = deepcopy(agent)
                    agent.receive(x, wait, elapsed)
                x = tuple(values)
                children.append((agent, x, agent.choose(x)))
            print("".join(str(w) for _, _, w in children), flush=True)
            saved = children
    print("done", flush=True)


if __name__ == "__main__":
    start()
