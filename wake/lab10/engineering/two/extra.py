"""The final two uncertainty sets. Forecast and outcome generation are separate."""

from collections import Counter, defaultdict, deque
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from line import PANELS
from tables import dump, load
from trial import exchange

METHODS = ("work", "quiet", "slots", "extra")


def words(prefix="", remaining=(2, 2, 2, 3)):
    if len(prefix) == 9:
        yield prefix
    for pos, count in enumerate(remaining):
        if count:
            new = list(remaining)
            new[pos] -= 1
            yield from words(prefix + ".ABX"[pos], tuple(new))


def proposals(frozen):
    """In a clean process, predict only the final tick after its input is seen."""
    models = json.loads(frozen)
    with TemporaryDirectory() as folder:
        for file in ("predict.py", "guard.py"):
            (Path(folder) / file).write_bytes(Path(file).read_bytes())
        with subprocess.Popen([sys.executable, "-B", "-E", "-S", "guard.py"], cwd=folder,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True, encoding="ascii") as child:
            child.stdin.write(json.dumps(models) + "\n")
            for word in words():
                result = json.loads(exchange(child, word))
                if result.keys() != models.keys():
                    raise ValueError("incomplete extra trial")
                for name, flags in sorted(result.items()):
                    if set(flags) - set("01?"):
                        raise ValueError("invalid answer")
                    yield dict(word=word, panel=name, **dict(zip(METHODS, flags, strict=True)))
            child.stdin.close()
            if child.stdout.read() or child.wait() != 0:
                raise ValueError("unexpected predictor exit")


def lights(word):
    """One byte per hidden-work condition, one bit per sequence of tie priorities."""
    output = {(s, d): [] for s in "AB" for d in range(2)}
    for hidden_at in range(-1, 9):
        byte = Counter()
        for choice in range(8):
            jobs = deque()
            rank = 0
            service = []
            for t, symbol in enumerate(word):
                if t == hidden_at:
                    jobs.append("H")
                if symbol == "X":
                    jobs.extend("BA" if choice & (1 << rank) else "AB")
                    rank += 1
                elif symbol != ".":
                    jobs.append(symbol)
                service.append(jobs.popleft() if jobs else ".")
            for lag in range(2):
                byte[service[8 - lag], lag] += 1 << choice
        for key in output:
            output[key].append(byte[key])
    return output


def assess(counts, pred, bright, total):
    possible = 0 < bright < total
    if possible:
        counts["split"] += 1
        counts["split_abstain" if pred == "?" else "split_answer"] += 1
    else:
        actual = str(int(bright == total))
        counts["forced" + actual] += 1
        if pred == actual:
            counts["safe" + actual] += 1
        else:
            counts["wasted" if pred == "?" else "contradicted"] += 1
    if pred == "?":
        counts["unanswered"] += total
    else:
        correct = bright if pred == "1" else total - bright
        counts["right"] += correct
        counts["wrong"] += total - correct


def reveal(proposed):
    answers = iter(load(proposed))
    rows = []
    stats = defaultdict(Counter)
    for word in words():
        outcomes = lights(word)
        for name, (_, source, lag) in PANELS.items():
            row = next(answers)
            if row["word"] != word or row["panel"] != name:
                raise ValueError("unmatched last-tick question")
            blocks = outcomes[source, lag]
            rows.append(dict(word=word, panel=name, lights=bytes(blocks).hex()))
            for scope, count in (("tie", 1), ("optional", 10)):
                bright = sum(number.bit_count() for number in blocks[:count])
                for method in METHODS:
                    assess(stats[scope, method], row[method], bright, 8 * count)
    if len(rows) != 60480 or next(answers, None) is not None:
        raise ValueError("incorrect extra denominator")
    fields = ("forced0 forced1 split safe0 safe1 contradicted wasted split_answer "
              "split_abstain right wrong unanswered").split()
    summary = [dict(scope=s, method=m, **{k: c[k] for k in fields})
               for (s, m), c in sorted(stats.items())]
    return {"last_outcomes.csv": dump(rows), "last_scores.csv": dump(summary)}
