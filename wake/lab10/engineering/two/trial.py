"""Send a frozen rule table and individual input symbols to a fresh interpreter."""

from itertools import permutations
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

METHODS = ("current", "vote", "recent", "work", "restart", "quiet", "matched")
GROUPS = {"free": "....AABB", "even": "..AABBXX", "heavy": "AABBXXXX"}


def orders():
    for group, letters in GROUPS.items():
        for word in sorted(set(permutations(letters))):
            yield group, "".join(word)


def exchange(child, value):
    child.stdin.write(value + "\n")
    child.stdin.flush()
    answer = child.stdout.readline()
    if not answer:
        raise ValueError("predictor closed before responding")
    return answer.rstrip("\n")


def run(rules, cases):
    """No plant or results in the child. Each tick is answered before the next."""
    models = json.loads(rules)
    if len(models) != 8:
        raise ValueError("wrong station count")
    script = Path("predict.py").read_text(encoding="ascii")
    with TemporaryDirectory() as folder:
        with subprocess.Popen([sys.executable, "-I", "-B", "-S", "-c", script],
                              cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True, encoding="ascii") as child:
            child.stdin.write(json.dumps(models) + "\n")
            for group, word in cases:
                if exchange(child, "!") != "ready":
                    raise ValueError("reset failed")
                answers = {code: [] for code in models}
                for symbol in word:
                    result = json.loads(exchange(child, symbol))
                    if result.keys() != models.keys():
                        raise ValueError("missing station")
                    for code, flags in result.items():
                        if len(flags) != len(METHODS) or set(flags) - set("01?"):
                            raise ValueError("invalid answers")
                        answers[code].append(flags)
                for code, flags in sorted(answers.items()):
                    columns = ("".join(v) for v in zip(*flags, strict=True))
                    yield dict(group=group, word=word, panel=code,
                               **dict(zip(METHODS, columns, strict=True)))
            child.stdin.close()
            if child.stdout.read() or child.wait() != 0:
                raise ValueError("unexpected predictor exit")


def build(rules):
    from tables import dump
    return dump(run(rules, orders()))
