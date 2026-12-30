"""Read-only advice from observations, optionally checked against an explicit model."""

from .contract import fields, identifier, require
from .learner import Predictor
from .residue import predict
from .selection import Selected


def compile_table(model):
    if isinstance(model, dict) and model.get("schema") == "columns-1":
        return Selected(model)
    return Predictor(model)


def possible(assumptions, history, query):
    fields(assumptions, "model", "starts")
    return predict(assumptions["model"], assumptions["starts"], history, query)


def forecast(reader, case, assumptions=None, *, after=None):
    fields(
        case,
        "query",
        "history",
        *(["start"] if isinstance(case, dict) and "start" in case else []),
    )
    query = identifier(case["query"])
    history = case["history"]
    start = case.get("start", False)
    require(type(start) is bool and type(history) is list, "invalid observation history")
    cut = 0
    for i, pair in enumerate(history):
        require(type(pair) is list and len(pair) == 2, "invalid history pair")
        for cell in pair:
            if cell is not None:
                identifier(cell)
            else:
                cut = i + 1
    if isinstance(reader, Selected):
        advice = reader.predict(history, query, start=start)
    else:
        require(isinstance(reader, Predictor), "expected a trained table")
        advice = reader.predict(history[cut:], query, start=start and not cut)
        advice["prefix_discarded"] = cut
    answer = advice["output"]
    result = {
        "advisory": True,
        "execution_authorized": False,
        "observed": advice,
        "output": answer,
        "reason": advice["reason"],
    }
    if assumptions is not None:
        allowed = possible(assumptions, history, query)
        result["compatible"] = allowed
        outputs = allowed["outputs"]
        if not outputs:
            result.update(output=None, reason="incompatible_model")
        elif len(outputs) > 1:
            result.update(output=None, reason="multiple_outputs")
        elif answer is not None and outputs != [answer]:
            result.update(output=None, reason="model_disagreement")
        elif answer is not None:
            result.update(reason="conditional_agreement")
    if after is not None:
        audit = monitor(reader, after)
        if query in audit["stopped"]:
            result.update(
                output=None, reason="past_contradiction", first_conflict=audit["stopped"][query]
            )
    return result


def monitor(reader, episodes):
    """Replay new complete episodes in order. Stop a contradicted request locally.

    A first error still counts. Do not let other requests, the rejected outcome,
    or later episodes retroactively improve earlier advice. Outcomes continue
    to arrive independently of whether a suggestion was given.
    """
    from .learner import _pairs

    require(isinstance(reader, (Predictor, Selected)), "expected a trained table")
    require(type(episodes) is list and episodes, "expected later episodes")
    width = reader.depth if isinstance(reader, Predictor) else 3
    stopped = {}
    runs = set()
    raw = {"right": 0, "wrong": 0, "held": 0}
    filtered = raw.copy()
    for episode in episodes:
        fields(episode, "run", "steps")
        run = identifier(episode["run"])
        require(run not in runs, "duplicate later run")
        runs.add(run)
        steps = _pairs(episode["steps"], allow_empty=False)
        for i, (q, actual) in enumerate(steps):
            left = max(0, i - width)
            answer = reader.predict([list(pair) for pair in steps[left:i]], q, start=left == 0)[
                "output"
            ]
            verdict = "held" if answer is None else "right" if actual == answer else "wrong"
            raw[verdict] += 1
            filtered["held" if q in stopped else verdict] += 1
            if verdict == "wrong" and q not in stopped:
                stopped[q] = {
                    "run": run,
                    "position": i + 1,
                    "suggested": answer,
                    "observed": actual,
                }
    return {
        "advisory": True,
        "execution_authorized": False,
        "frozen": raw,
        "stop_on_conflict": filtered,
        "stopped": dict(sorted(stopped.items())),
    }
