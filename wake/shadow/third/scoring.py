"""Post-hoc alone. This module does not use the projection generator or checker."""
from collections import Counter


def truth(case):
    q = case["query"]
    start, end = q["scope"][2:]
    inventory = {i: (key, value) for i, key, value in case["initial"]}
    for index, (key, value, accepted) in enumerate(case["actions"], 1):
        if accepted:
            assert index not in inventory
            inventory[index] = key, value
    actual = {slot: value for slot, (key, value) in inventory.items()
              if start <= slot <= end and key == q["job"]}
    if not actual:
        return "zero", actual
    if len(actual) >= 2:
        return "repeat", actual
    return ("once" if list(actual.values()) == [q["expected"]] else "mismatch"), actual


def admissible(case, history, record):
    # Is the actual history itself allowed by the observations?
    if case["model"] == "open":
        return True
    contradicted = set()
    for turn in record["turns"]:
        for name, page in turn["reply"].get("data", {}).items():
            if page is None or page["scope"] != case["query"]["scope"]:
                continue
            if any(history.get(i) != value for i, value in page["closed"]):
                contradicted.add(name if name in ("I", "J") else "P")
    return len(contradicted) <= 1


def score(cases, traces):
    rows = []
    for item in cases:
        case, name = item["scene"], item["id"]
        fact, actual = truth(case)
        answers = {}
        for method, log in traces[name].items():
            turns, result = log["turns"], log["result"]
            fits = admissible(case, actual, log)
            assert fits, (name, method, "out of model")
            assert result["reason"] != "invalid", (name, method, "unexpected rejection")
            reads = sum(len(t["reply"].get("data", {})) for t in turns)
            supported = (fits and result["basis"] == "conditional" and
                         result["reason"] == fact and result["possible"] == [fact])
            answers[method] = dict(**result, supported=supported, reads=reads,
                                   rounds=len(turns), wait=int(len(turns) == 2))
        rows.append(dict(id=name, fact=fact, model=case["model"], answers=answers))
    return rows


def counts(rows, method):
    c = Counter()
    for row in rows:
        answer = row["answers"][method]
        valid = row["fact"] == "once"
        decision = answer["decision"]
        c["n"] += 1
        c["valid" if valid else "invalid"] += 1
        if decision == "use":
            c["correct_use" if valid else "false_use"] += 1
        else:
            c["false_stop" if valid else "stop_invalid"] += 1
        if decision == "unknown":
            c["unknown"] += 1
            c["unknown_valid" if valid else "unknown_invalid"] += 1
        else:
            if decision == "deny":
                c["false_denial" if valid else "deny_invalid"] += 1
            if answer["reason"] != row["fact"]:
                c["wrong_reason"] += 1
            elif answer["supported"]:
                c["supported"] += 1
            else:
                c["unsupported_correct"] += 1
        for key in ("reads", "rounds", "wait"):
            c[key] += answer[key]
    assert c["valid"] == c["correct_use"] + c["false_stop"]
    assert c["invalid"] == c["false_use"] + c["stop_invalid"]
    assert c["false_stop"] == c["unknown_valid"] + c["false_denial"]
    assert c["n"] == c["unknown"] + c["wrong_reason"] + c["supported"] + c["unsupported_correct"]
    keys = ("n valid invalid correct_use false_use false_stop stop_invalid false_denial deny_invalid "
            "unknown unknown_valid unknown_invalid wrong_reason supported unsupported_correct reads rounds wait")
    return {k: c[k] for k in keys.split()}


def summarize(rows):
    methods = list(rows[0]["answers"])
    table = lambda subset: {m: counts(subset, m) for m in methods}
    result = {"all": table(rows)}
    for model in ("bounded", "open"):
        result[model] = table([r for r in rows if r["model"] == model])
    return result
