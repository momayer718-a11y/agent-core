"""Reveal the plant only after the prediction table has been frozen."""

from collections import Counter, defaultdict

from line import PANELS, line, show
from tables import dump, load
from trial import METHODS, orders

CONDITIONS = ("base", "reverse", "hidden")
CONTRASTS = (("current", "work"), ("vote", "work"), ("recent", "work"),
             ("restart", "work"), ("work", "quiet"), ("matched", "quiet"))


def reveal(word, code):
    priority, source, lag = PANELS[code]
    result = {}
    for condition in CONDITIONS:
        first = ("B" if priority == "A" else "A") if condition == "reverse" else priority
        done, _, tail = line(word, first, 4 if condition == "hidden" else None)
        result[condition] = show(done, source, lag)
        result[condition + "_done"] = done
        result[condition + "_tail"] = tail or "-"
        result[condition + "_pending"] = int(lag == 1 and done[-1] == source)
    return result


def grade(actual, answers):
    return "".join("u" if b == "?" else "c" if a == b else "w"
                   for a, b in zip(actual[5:], answers[5:], strict=True))


def accumulate(counts, flags):
    counts.update(flags)
    counts["all_right"] += flags == "ccc"
    counts["with_error"] += "w" in flags
    counts["no_answer"] += flags == "uuu"


def summary_rows(summary, panel=False):
    for key, c in sorted(summary.items()):
        row = dict(zip(("group", "condition", "method", "panel") if panel else
                       ("group", "condition", "method"), key, strict=True))
        yield dict(**row, ticks=c["c"] + c["w"] + c["u"], right=c["c"], wrong=c["w"],
                   unanswered=c["u"], all_right=c["all_right"], with_error=c["with_error"],
                   no_answer=c["no_answer"])


def paired_rows(changes):
    for (group, condition, old, new), c in sorted(changes.items()):
        matrix = {a + b: c[a + b] for a in "cwu" for b in "cwu"}
        yield dict(group=group, condition=condition, before=old, after=new, **matrix)


def build(forecasts):
    recorded = iter(load(forecasts))
    scores, panels, paired = (defaultdict(Counter) for _ in range(3))
    observed = []
    for group, word in orders():
        for code in sorted(PANELS):
            row = next(recorded)
            if (row["group"], row["word"], row["panel"]) != (group, word, code):
                raise ValueError("prediction order mismatch")
            actual = reveal(word, code)
            observed.append(dict(group=group, word=word, panel=code, **actual))
            for condition in CONDITIONS:
                outcomes = {m: grade(actual[condition], row[m]) for m in METHODS}
                for method, result in outcomes.items():
                    accumulate(panels[group, condition, method, code], result)
                    for g in (group, "all"):
                        accumulate(scores[g, condition, method], result)
                for old, new in CONTRASTS:
                    transition = [a+b for a, b in zip(outcomes[old], outcomes[new], strict=True)]
                    for g in (group, "all"):
                        paired[g, condition, old, new].update(transition)
    if next(recorded, None) is not None or len(observed) != 26880:
        raise ValueError("unexpected holdout size")
    return {"outcomes.csv": dump(observed), "scores.csv": dump(summary_rows(scores)),
            "panels.csv": dump(summary_rows(panels, True)), "paired.csv": dump(paired_rows(paired))}
