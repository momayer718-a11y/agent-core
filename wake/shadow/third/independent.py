"""Independent audit from actions, channel contracts and transcript. Standard library only."""
import itertools
import json

ROUTES = {"stop": "", "single": "A", "twin": "AB", "label": "AT", "same": "AB",
          "tagged": "AT", "removed": "A", "cross": "AI", "reread": "AI",
          "lookup": "AI", "full": "AI"}
BADGE = dict(A="feed", B="branch", T="independent", I="commit", J="state")


def equal(a, b, where):
    if json.dumps(a, sort_keys=True) != json.dumps(b, sort_keys=True):
        raise ValueError("mismatch: " + where)


def history(c):
    q = c["query"]
    assert q["scope"][2:] == [1, 4]
    assert c["initial"] == [[0, q["job"], q["expected"]]]
    assert len(c["actions"]) == 5 and c["actions"][4] == [q["job"], q["expected"], True]
    return tuple(value if accepted and key == q["job"] else None
                 for key, value, accepted in c["actions"][:4])


def reason(values, expected):
    events = [v for v in values if v is not None]
    if len(events) == 1:
        return "once" if events[0] == expected else "mismatch"
    return "zero" if not events else "repeat"


def source(ch):
    return "P" if ch in "ABT" else ch


def reference_sheet(c, ch, t, actual):
    q = c["query"]
    fault = c["fault"]
    value = q["expected"]
    root = source(ch)
    options = [g[1:] for g in c["gaps"] if g.startswith(root)]
    if "off" in options:
        return None
    end = 3 if "old" in options else 4
    rows = []
    for pos, v in enumerate(actual, 1):
        if pos > end or str(pos) in options or (t == 0 and str(pos)+"late" in options):
            continue
        if fault and fault[0] in (root, "*") and fault[1] == str(pos):
            if fault[2] == "~":
                v = value if v is None else value+1 if v == value else None
            else:
                v = {"+": value, "!": value+1, "-": None}[fault[2]]
        rows.append([pos, v])
    return dict(job=q["job"], scope=q["scope"][:3]+[end], closed=rows, badge=BADGE[ch])


def possible(sheets, model, expected):
    # Omit one entire root, then solve the remaining slot constraints by intersection.
    domain = (None, expected, expected+1)
    if model == "open":
        return set(itertools.product(domain, repeat=4))
    out = set()
    for ignore in "PIJ":
        choices = [set(domain) for _ in range(4)]
        for root, cells in sheets:
            if root != ignore:
                for i, value in cells.items():
                    choices[i-1].intersection_update((value,))
        out.update(itertools.product(*choices))
    return out


def reply(reason, basis="none", feasible=None, n=None):
    verdict = {"none": "unknown"}.get(basis, "use" if reason == "once" else "deny")
    return dict(decision=verdict, reason=reason, basis=basis, possible=feasible, worlds=n)


def contract(sheets, c, method, actual):
    target = c["query"]["expected"]
    if method in ("single", "twin", "label"):
        if any(len(s[1]) < 4 for s in sheets):
            return reply("incomplete")
        if sheets[0][1] != sheets[-1][1]:
            return reply("disagree")
        return reply(reason(sheets[0][1].values(), target), "guess")
    worlds = possible(sheets, c["model"], target)
    assert actual in worlds
    options = sorted({reason(h, target) for h in worlds})
    if len(options) == 1:
        return reply(options[0], "conditional", options, len(worlds))
    return reply("unbounded" if c["model"] == "open" else "ambiguous", "none", options, len(worlds))


def reconstruct(c, method):
    actual = history(c)
    start = {k: c[k] for k in ("query", "model")} | {"method": method}
    sheets, turns, cost = [], [], 0
    result = reply("policy")
    for t in range(2):
        if method == "stop":
            break
        if t == 1:
            if method != "full" and not (method in ("reread", "lookup") and result["reason"] == "ambiguous"):
                break
            channels = "I" if method == "reread" else "J"
        else:
            channels = ROUTES[method]
        gate = c["gate"]
        request = {"at": t, "read": list(channels)}
        response = {"at": t, "before": "ok"}
        turns.append(dict(request=request, reply=response))
        if gate == "pre"+str(t) or (t and gate == "move1"):
            response["before"] = "changed" if gate == "move1" else "denied"
            result = reply(response["before"])
            break
        cost += len(channels)
        response["data"] = {ch: reference_sheet(c, ch, t, actual) for ch in channels}
        if gate == "post"+str(t) or (t == 0 and gate == "move0"):
            response["after"] = "changed" if gate == "move0" else "denied"
            result = reply(response["after"])
            break
        response["after"] = "ok"
        for ch, sheet in response["data"].items():
            cells = dict(sheet["closed"]) if sheet and sheet["scope"][-1] == 4 else {}
            sheets.append((source(ch), cells))
        result = contract(sheets, c, method, actual)
    assert cost <= 3 and len(turns) <= 2
    log = dict(start=start, turns=turns, result=result)
    scored = dict(**result, reads=cost, wait=max(len(turns)-1, 0), rounds=len(turns),
                  supported=result["basis"] == "conditional")
    return log, scored


def table(rows):
    result = {}
    for method in ROUTES:
        pairs = [(row["fact"], row["answers"][method]) for row in rows]
        valid = sum(f == "once" for f, a in pairs)
        yes = [f for f, a in pairs if a["decision"] == "use"]
        no = [f for f, a in pairs if a["decision"] == "deny"]
        pending = [f for f, a in pairs if a["decision"] == "unknown"]
        wrong = sum(a["decision"] != "unknown" and a["reason"] != f for f, a in pairs)
        proved = sum(a["supported"] for _, a in pairs)
        result[method] = dict(n=len(rows), valid=valid, invalid=len(rows)-valid,
                              correct_use=yes.count("once"), false_use=len(yes)-yes.count("once"),
                              false_stop=valid-yes.count("once"),
                              stop_invalid=len(rows)-valid-len(yes)+yes.count("once"),
                              false_denial=no.count("once"), deny_invalid=len(no)-no.count("once"),
                              unknown=len(pending), unknown_valid=pending.count("once"),
                              unknown_invalid=len(pending)-pending.count("once"),
                              wrong_reason=wrong, supported=proved,
                              unsupported_correct=len(yes)+len(no)-wrong-proved,
                              **{k: sum(a[k] for _, a in pairs) for k in ("reads", "rounds", "wait")})
    return result


def verify_batch(cases, logs, result):
    keys = [item["id"] for item in cases]
    assert len(keys) == len(set(keys))
    equal(sorted(logs), sorted(keys), "log ids")
    equal([r["id"] for r in result["rows"]], keys, "row ids")
    for item, row in zip(cases, result["rows"], strict=True):
        c, name = item["scene"], item["id"]
        expected = dict(id=name, fact=reason(history(c), c["query"]["expected"]), model=c["model"], answers={})
        equal(sorted(logs[name]), sorted(ROUTES), name + " methods")
        for method in ROUTES:
            log, answer = reconstruct(c, method)
            equal(logs[name][method], log, name + " " + method + " wire")
            expected["answers"][method] = answer
        equal(row, expected, name + " scored")
    rows = result["rows"]
    grouped = {"all": table(rows)}
    for model in ("bounded", "open"):
        grouped[model] = table([r for r in rows if r["model"] == model])
    equal(result["counts"], grouped, "group counts")
    seeds = {k.split(".")[0] for k in keys}
    equal(result["by_seed"], {s: table([r for r in rows if r["id"].startswith(s+".")])
                              for s in seeds}, "seed counts")
    return len(cases)*len(ROUTES)
