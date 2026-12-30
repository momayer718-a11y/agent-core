"""Find a concrete pair of observations, never edit a dependency graph."""

from collections.abc import Mapping
import re


def _token(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value
    ):
        raise ValueError("expected an identifier or an opaque digest")
    return value


def compare(history: list[dict]) -> dict:
    """Compare a stable deterministic process over the *recorded* inputs.

    Only exact equality matters. For each candidate, at most one example is
    returned. Missing factors or a change of process break the interpretation.
    A witnessed change does not authorize running anything.
    """
    if not isinstance(history, list) or not history:
        raise ValueError("a nonempty list of observations is required")
    names = None
    runs = set()
    seen = {}
    for row in history:
        if not isinstance(row, Mapping) or set(row) != {"run", "inputs", "output"}:
            raise ValueError("expected run, inputs and output")
        run, inputs, output = _token(row["run"]), row["inputs"], _token(row["output"])
        if run in runs or not isinstance(inputs, Mapping) or not inputs:
            raise ValueError("duplicate run or missing inputs")
        runs.add(run)
        fields = tuple(sorted(_token(k) for k in inputs))
        if names is not None and names != fields:
            raise ValueError("each observation must cover the same inputs")
        names = fields
        values = tuple(_token(inputs[k]) for k in names)
        seen.setdefault(values, {}).setdefault(output, run)

    # Two outputs on exactly the same recorded inputs contradict the model.
    conflicts = [
        list(outputs.values())[:2] for outputs in seen.values() if len(outputs) > 1
    ]
    found = {}
    if not conflicts:
        for i, name in enumerate(names):
            others = {}
            for values, outputs in seen.items():
                key = values[:i] + values[i + 1 :]
                output, run = next(iter(outputs.items()))
                old, partner = others.setdefault(key, (output, run))
                if output != old:
                    found[name] = [partner, run]
                    break
    return {
        "runs": len(runs),
        "distinct_inputs": len(seen),
        "contradictions": conflicts,
        "pairs": found,
        "unresolved": [name for name in names if name not in found],
    }
