"""One independent state per stream. No generator, device or new outcomes."""

import json
import sys


def learn(old):
    result = {}
    for key in sorted(old[0]):
        values, answers = zip(*(record[key] for record in old))
        if len(set(answers)) != 1:
            raise ValueError("old table was inconsistent")
        result[key] = {"proposal": answers[0], "low": min(values), "high": max(values)}
    return result


def pre(scope):
    """Rotate the risk set, preserving its size exactly for all controls."""
    return [scope, scope[-1:] + scope[:-1], scope[-2:] + scope[:-2], scope[-3:] + scope[:-3]]


def serve():
    initial = json.loads(input())
    rules = learn(initial["past"])
    print(json.dumps(rules, sort_keys=True), flush=True)
    count = initial["streams"]
    keys = list(rules)
    previous = [dict.fromkeys(keys, "0") for _ in range(count)]
    for message in sys.stdin:
        event = json.loads(message)
        if event == "begin":
            # Before the first query, seal the entire next scope for each stream.
            result = [pre("".join(row[q] for q in keys)) for row in previous]
        else:
            result = []
            for state, (q, reading) in zip(previous, event, strict=True):
                rule = rules[q]
                bit = "0" if rule["low"] <= reading <= rule["high"] else "1"
                result.append([rule["proposal"], bit])
                state[q] = bit
        print(json.dumps(result, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    serve()
