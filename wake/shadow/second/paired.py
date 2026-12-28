"""Post-hoc paired checks on the two fixed cohorts. No new scenarios."""
from collections import Counter
import json
from pathlib import Path


def compare(rows):
    result = {}
    for old, new in (("claim", "echo"), ("claim", "pair"), ("pair", "bound"),
                     ("b_claim", "bound"), ("a_bound", "bound"), ("bound", "bound+4"),
                     ("bound+2", "bound+4")):
        by_fact = {"valid": Counter(), "invalid": Counter()}
        changes = {"prevented_false_use": [], "new_false_use": [],
                   "restored_correct_use": [], "lost_correct_use": [], "new_false_denial": []}
        for row in rows:
            def get(method):
                if "+" in method:
                    advice = row["path"][:int(method[-1])+1][-1]
                else:
                    advice = row["initial"][method]
                return advice.split(":")[0]
            a, b = get(old), get(new)
            valid = row["actual"] == "once"
            by_fact["valid" if valid else "invalid"][a + " -> " + b] += 1
            if a == "use" and b != "use":
                changes["lost_correct_use" if valid else "prevented_false_use"].append(row["id"])
            if a != "use" and b == "use":
                changes["restored_correct_use" if valid else "new_false_use"].append(row["id"])
            if valid and a != "deny" and b == "deny":
                changes["new_false_denial"].append(row["id"])
        result[old + " -> " + new] = dict(transitions=by_fact, changed_ids=changes)
    return result


if __name__ == "__main__":
    home = Path(__file__).resolve().parent
    rows = [r for f in ("directed", "blind") for r in json.loads((home / (f+".json")).read_text())["rows"]]
    print(json.dumps(compare(rows), indent=2))
