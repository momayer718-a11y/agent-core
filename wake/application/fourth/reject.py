"""Corrupt copies of validated records. No new delivery runs."""
from copy import deepcopy
from audit import archive, audit, verify_rows
from bound import certify


def refused(label, check, error):
    try:
        check()
    except ValueError as exc:
        if error not in str(exc):
            raise
        return label
    raise RuntimeError("accepted " + label)


def faults(data):
    rejected = []
    rows = data["baseline"]["tx"]
    rejected.append(refused("missing", lambda: verify_rows(rows[:-1], "tx"), "missing history"))
    rejected.append(refused("duplicate", lambda: verify_rows(rows[1:] + rows[1:2], "tx"),
                            "repeated history"))
    rows = deepcopy(data["T"]["frozen"])
    target = next(r for r in rows if r["floor"] == "100")
    target["reads"][0][1] = target["book"]
    rejected.append(refused("restored_paper", lambda: verify_rows(rows, "T", data["MT"]["plans"]),
                            "observation or action"))
    rows = deepcopy(data["edge"]["cut"])
    target = next(r for r in rows if r["floor"] == "100")
    target["receipts"].pop()
    rejected.append(refused("hidden_delivery", lambda: verify_rows(rows, "cut"), "receiver history"))
    rows = deepcopy(data["baseline"]["hold"])
    rows[0]["metrics"]["resolved"] = 1
    rejected.append(refused("unknown_as_success", lambda: verify_rows(rows, "hold"),
                            "outcome accounting"))
    rows = deepcopy(data["edge"]["late"])
    target = next(r for r in rows if r["floor"] == "100")
    target["receipts"].reverse()
    rejected.append(refused("wrong_order", lambda: verify_rows(rows, "late", data["T"]["plans"]),
                            "receiver history"))
    rows = deepcopy(data["baseline"]["guess"])
    rows[0]["metrics"]["cost"] += 1
    rejected.append(refused("cost", lambda: verify_rows(rows, "guess"), "outcome accounting"))
    tree = deepcopy(data["N"]["plans"]["100"])
    tree["10"]["tree"] = {"act": "RCC"}
    rejected.append(refused("unsafe_leaf", lambda: certify("N", "100", tree), "unsafe terminal"))
    tree = deepcopy(data["T"]["plans"]["110"])
    tree["10"]["tree"]["next"].popitem()
    rejected.append(refused("missing_answer", lambda: certify("T", "110", tree), "missing or impossible"))
    return rejected


if __name__ == "__main__":
    records = archive()
    audit(records)
    print(faults(records))
