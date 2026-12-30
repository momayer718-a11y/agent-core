"""Frozen predictor. Receives learned tables followed by one input symbol per call."""

import json
import sys


def tokens(word, recipe):
    """Map a prefix to candidate work completions. F takes oldest, L newest."""
    jobs = []
    completed = []
    for entry in word:
        if entry == "X":
            jobs.extend(recipe[1:3])
        elif entry != ".":
            jobs.append(entry)
        completed.append(jobs.pop(0 if recipe[0] == "F" else -1) if jobs else ".")
    if recipe[3] == "1":
        return ["."] + completed[:-1]
    return completed


def prediction(counts, majority=False):
    zero, one = counts
    if zero == one or (not majority and zero and one):
        return "?"
    return "1" if one > zero else "0"


def consensus(states, rules):
    votes = {mapping.get(states[recipe], "?") for recipe, mapping in rules.items()}
    return next(iter(votes)) if len(votes) == 1 else "?"


METHODS = ("current", "vote", "recent", "work", "restart", "quiet", "matched")


def evaluate(prefix, models):
    """Predict from the observed prefix alone. No past or future returns needed."""
    recipes = {key for model in models.values() for part in ("work", "quiet", "matched")
               for key in model[part]}
    state = {key: tokens(prefix, key)[-1] for key in recipes}
    cleared = {key: tokens(prefix[-1], key)[-1] for key in recipes}
    results = {}
    for panel, model in models.items():
        now = model["current"].get(prefix[-1], [0, 0])
        recent = model["recent"].get(prefix[-3:], [0, 0])
        parts = (prediction(now), prediction(now, True), prediction(recent),
                 consensus(state, model["work"]), consensus(cleared, model["work"]),
                 consensus(state, model["quiet"]), consensus(state, model["matched"]))
        results[panel] = "".join(parts)
    return results


def main():
    models = json.loads(sys.stdin.readline())
    prefix = ""
    for line in sys.stdin:
        symbol = line.rstrip("\n")
        if symbol == "!":
            prefix = ""
            print("ready", flush=True)
        elif symbol in (".", "A", "B", "X"):
            prefix += symbol
            print(json.dumps(evaluate(prefix, models), sort_keys=True), flush=True)
        else:
            raise ValueError("invalid input symbol")


if __name__ == "__main__":
    main()
