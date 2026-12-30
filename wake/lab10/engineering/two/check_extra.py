"""Check the last-tick evidence by job ranks and eight concurrent bit columns."""

from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
import json

from check_line import PORTS, match, rows
from check_models import recode


def orders():
    result = set()
    ticks = set(range(9))
    for x in combinations(range(9), 3):
        for a in combinations(sorted(ticks - set(x)), 2):
            for b in combinations(sorted(ticks - set(x) - set(a)), 2):
                result.add("".join("A" if i in a else "B" if i in b else "X" if i in x else "."
                                   for i in range(9)))
    match(len(result), 7560, "nine-symbol words")
    return sorted(result)


def masks(word):
    """Finish date of ticket k is k + max(arrival[i]-i for i <= k)."""
    all_cases = defaultdict(list)
    for h in range(-1, 9):
        jobs = []
        bit = 1
        for time, letter in enumerate(word):
            if time == h:
                jobs.append((time, 0, 0))
            if letter == "X":
                b_first = sum(1 << order for order in range(8) if order & bit)
                a_first = 255 - b_first
                jobs.extend([(time, a_first, b_first), (time, b_first, a_first)])
                bit *= 2
            elif letter in "AB":
                jobs.append((time, 255 * (letter == "A"), 255 * (letter == "B")))
        last = {}
        bias = 0
        for k, (date, a, b) in enumerate(jobs):
            bias = max(bias, date - k)
            last[k+bias] = a, b
        for index, source in enumerate("AB"):
            for delay in (0, 1):
                all_cases[source, delay].append(last.get(8-delay, (0, 0))[index])
    return {k: bytes(v) for k, v in all_cases.items()}


def answers(word, model):
    def agree(votes):
        choices = set(votes)
        return choices.pop() if len(choices) == 1 else "?"
    def answer(which):
        return agree(mapping[recode(word, code)[-1]] for code, mapping in model[which].items())
    code, table = next(iter(model["work"].items()))
    codes = ("FAB" + code[-1], "FBA" + code[-1])
    slot = agree(table[recode(word, c)[-1]] for c in codes)
    prior = agree(table[recode(word, c)[-2]] for c in codes)
    gap = "0" if slot == prior == "0" else "?"
    return dict(work=answer("work"), quiet=answer("quiet"), slots=slot, extra=gap)


def summary(counter, size):
    total = sum(counter.values())
    dark = sum(n for (hits, _), n in counter.items() if hits == 0)
    lit = sum(n for (hits, _), n in counter.items() if hits == size)
    wrong = counter[0, "1"] + counter[size, "0"]
    waste = counter[0, "?"] + counter[size, "?"]
    split = total - dark - lit
    skipped = sum(n for (_, pred), n in counter.items() if pred == "?")
    ok = sum(n * hits for (hits, p), n in counter.items() if p == "1")
    ok += sum(n * (size-hits) for (hits, p), n in counter.items() if p == "0")
    return [dark, lit, split, counter[0, "0"], counter[size, "1"], wrong, waste,
            split - skipped + waste, skipped - waste, ok, (total - skipped) * size - ok,
            skipped * size]


def check():
    predictions = rows("last_predictions.csv")
    outcomes = rows("last_outcomes.csv")
    models = json.loads(Path("rules.json").read_bytes())
    totals = defaultdict(Counter)
    for word in orders():
        by_port = masks(word)
        for key, (_, source, d) in PORTS.items():
            proposed = answers(word, models[key])
            observed = by_port[source, int(d)]
            match(next(predictions), dict(word=word, panel=key, **proposed), "last prediction")
            match(next(outcomes), dict(word=word, panel=key, lights=observed.hex()), "all 80 outcomes")
            for scope, sample in (("tie", observed[:1]), ("optional", observed)):
                positive = int.from_bytes(sample, "big").bit_count()
                implied = "0" if not positive else ("1" if positive == 8 * len(sample) else "?")
                method = "slots" if scope == "tie" else "extra"
                match(proposed[method], implied, ("claimed boundary", word, key, scope))
                for name, pred in proposed.items():
                    totals[scope, name][positive, pred] += 1
    match(next(predictions, None), None, "extra predictions")
    match(next(outcomes, None), None, "extra outcomes")
    for row in rows("last_scores.csv"):
        scope, name = row.pop("scope"), row.pop("method")
        group = totals.pop((scope, name))
        match(sum(group.values()), 60480, "last-tick denominator")
        match(list(map(int, row.values())), summary(group, 8 if scope == "tie" else 80),
              (scope, name))
    match(totals, {}, "missing uncertainty results")
    print("independent slot bounds, 60480 questions, 4838400 allowed outcomes", flush=True)


if __name__ == "__main__":
    check()
