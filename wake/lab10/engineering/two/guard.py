"""Last-tick answers under two explicit kinds of uncertainty. No plant access."""

from collections import deque
import json
import sys

from predict import evaluate


def margins(word, model):
    if len(model["work"]) != 1:
        raise ValueError("expected one retained work representation")
    recipe, mapping = next(iter(model["work"].items()))
    if recipe[0] != "F" or mapping["."] != "0" or {mapping["A"], mapping["B"]} != {"0", "1"}:
        raise ValueError("only the frozen single-source FIFO maps are supported")
    queue = deque()
    marks = ["0", "0"]
    for c in word:
        if c == "X":
            queue.extend(("?", "?"))
        elif c != ".":
            queue.append(mapping[c])
        marks.append(queue.popleft() if queue else "0")
    index = len(marks) - 1 - int(recipe[-1])
    ordinary = marks[index]
    extra = "0" if ordinary == marks[index - 1] == "0" else "?"
    return ordinary + extra


def main():
    models = json.loads(sys.stdin.readline())
    for line in sys.stdin:
        word = line.strip()
        if len(word) != 9 or sorted(word) != list("..AABBXXX"):
            raise ValueError("unexpected extra trial")
        earlier = evaluate(word, models)
        response = {name: earlier[name][3] + earlier[name][5] + margins(word, model)
                    for name, model in models.items()}
        print(json.dumps(response, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
