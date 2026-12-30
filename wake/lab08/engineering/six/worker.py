"""A new reader, with no wall clock, labels or supplied decisions."""

from copy import deepcopy
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from board_reader import Receiver
from clockwork import Clock
from habit import Habit


def main():
    constructors = {"one": Habit, "two": Clock, "three": Receiver}
    while True:
        assignment = json.loads(input())
        if not assignment:
            print("done", flush=True)
            return
        family, rule = assignment
        prior = []
        while True:
            queries = json.loads(input())
            if not queries:
                break
            following = []
            answer = []
            for parent, distance, complete, known in queries:
                if parent == -1:
                    if prior or (distance, complete, known) != (-1, -1, -1):
                        raise ValueError("invalid root")
                    worker = constructors[family](rule)
                    gap = None
                else:
                    previous, last_wait = prior[parent]
                    if not last_wait < complete <= known <= distance:
                        raise ValueError("completion unavailable at decision")
                    worker = deepcopy(previous)
                    elapsed = (complete if rule == "finish" else known) - last_wait
                    worker.receive(last_wait, complete - last_wait, elapsed)
                    gap = distance
                vote = worker.choose(gap)
                answer.append(str(vote))
                following.append((worker, vote))
            print("".join(answer), flush=True)
            prior = following


if __name__ == "__main__":
    main()
