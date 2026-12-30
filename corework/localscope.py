"""Minimal evidence local to one observation, retaining both directions.

Called only with validated in-process projections. No comparisons or
receipts are removed, even if the global partition is inconsistent.
"""

from .maskvote import votes
from .peermatch import compare
from .splitsets import minimal


def _guards(columns, peers, positive):
    width = len(columns)
    opposite = [p for p in peers if p["gain"] != positive]
    choices = minimal(width, [p["different"] for p in opposite])
    if not choices:
        return []
    name = "gain" if positive else "other"
    result = []
    for group in votes(width, choices, peers):
        if not group[name]:
            continue
        mask = group["mask"]
        # Intersection with exactly one selected column proves its necessity.
        picks = set(mask)
        witness = {}
        for row in opposite:
            overlap = picks.intersection(row["different"])
            if len(overlap) == 1:
                witness.setdefault(columns[overlap.pop()], row["id"])
            if len(witness) == len(mask):
                break
        if len(witness) != len(mask) or group["state"] != name:
            raise ValueError("unverified local certificate")
        result.append(
            {
                "columns": [columns[i] for i in mask],
                "matches": group[name],
                "necessary": witness,
            }
        )
    return result


def _check(columns, target, examples, labels):
    """Every retained set needs at least one match and no opposite match."""
    base = {"mode": "withheld", "gain": [], "other": [], "clash": None}
    if target["missing"]:
        return {**base, "state": "missing"}
    peers = [{**x, "gain": labels[x["id"]]} for x in compare(target["values"], examples)]
    good, bad = (
        [x["id"] for x in peers if x["gain"] == flag and not x["different"]]
        for flag in (True, False)
    )
    if good and bad:
        return {**base, "state": "conflict", "clash": [good[0], bad[0]]}
    if len({r["gain"] for r in peers}) < 2:

        def exact(names):
            return (
                [{"columns": columns.copy(), "matches": names, "necessary": None}]
                if names
                else []
            )

        mode = "exact"
        gain, other = exact(good), exact(bad)
    else:
        mode = "local"
        gain = _guards(columns, peers, True)
        other = _guards(columns, peers, False)
    if gain and other:
        state = "ambiguous"
    elif gain:
        state = "consistent"
    elif other:
        state = "opposed"
    else:
        state = "unseen"
    return {"state": state, "mode": mode, "gain": gain, "other": other, "clash": None}


def _describe(data):
    words = {
        "missing": "本件条件缺证",
        "conflict": "本件完整相同的旧例得失冲突",
        "consistent": "仅找到支持条件",
        "opposed": "仅找到反面条件",
        "ambiguous": "正反两种条件都能找到",
        "unseen": "没有足够的相符先例",
    }
    result = ["  本件另查，" + words[data["state"]] + "。保留整本结论。"]
    if data["clash"]:
        result.append("  本件相冲的两条旧例为 " + " 与 ".join(data["clash"]) + "。")
    for kind, label in [("gain", "支持"), ("other", "反面")]:
        for row in data[kind]:
            result.append(
                f"  {label}条件 {'、'.join(row['columns'])}，匹配 {'、'.join(row['matches'])}。"
            )
            if row["necessary"]:
                evidence = "，".join(
                    f"删 {key} 会混入 {row['necessary'][key]}" for key in row["columns"]
                )
                result.append("    " + evidence + "。")
            else:
                result.append("    证据只有一类，按全部条件精确匹配。")
    return result
