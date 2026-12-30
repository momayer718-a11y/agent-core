"""A fresh process replays a policy from anonymous arrivals and returns only."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from localrule import next_wait
from retry import read


def action(key, history, arrival):
    if key == "erase":
        return next_wait((), arrival)
    if key == "lag":
        return next_wait(history[:-1], arrival)
    if key in ("confirm", "confirm3"):
        # This form uses two adjacent immediate high costs and no slow
        # return since. It does not consume a saved action as an input.
        span = 3 if key == "confirm3" else 1
        signals = ""
        low = None
        for a, sub, finish in history:
            x = finish - sub
            if a == sub:
                signals += "H" if low is not None and x > low + 1 else "I"
            else:
                signals += "q" if x <= low else "s"
            low = x if low is None else min(x, low)
        return int(any(signals.endswith("HH" + j * "q") for j in range(span)))
    method, _, scale = key.partition(".")
    if method in ("wrong", "displaced") and history:
        elapsed = [f - s for _, s, f in history]
        history = tuple((a, s, s + elapsed[j - 1]) for j, (a, s, _) in enumerate(history))
    if method == "wrong":
        return next_wait(history, arrival)
    if method == "displaced":
        method = "fall"
    return read(history, arrival, method, int(scale) if scale else 0)


def replay():
    while True:
        key = json.loads(input())
        if not key:
            print("closed", flush=True)
            break
        parents = []
        while True:
            batch = json.loads(input())
            if not batch:
                break
            pending, output = [], []
            for node, returned, arrival in batch:
                if node == -1:
                    if parents or returned != -1:
                        raise ValueError("invalid initial receipt")
                    past = ()
                else:
                    old, tick, chosen = parents[node]
                    if not tick + chosen < returned <= arrival:
                        raise ValueError("invalid chronology")
                    past = old + ((tick, tick + chosen, returned),)
                vote = action(key, past, arrival)
                pending.append((past, arrival, vote))
                output.append(str(vote))
            print("".join(output), flush=True)
            parents = pending


if __name__ == "__main__":
    replay()
