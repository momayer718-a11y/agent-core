"""Both policies on the reserved calendar. Keep development rescoring separate."""

from experiment import boards
from revision import returned


def holdout():
    return boards("hold", 9, 3, 5400, revision=returned)


def rescore(original):
    """Study the change in the development set without replacing any original results."""
    outputs = boards("dev", 8, 2, 2400, revision=returned)
    result = {}
    for name, content in outputs.items():
        if name == "dev_totals.csv":
            lines = content.splitlines(keepends=True)
            kept = [s for s in lines if b",revision," not in s]
            if b"".join(kept) != original[name]:
                raise ArithmeticError("development totals changed")
            update = [s for s in lines if b",revision," in s]
            result["dev_revision_totals.csv"] = lines[0] + b"".join(update)
        elif name in ("dev_revision.csv", "dev_revision_shift.csv"):
            result[name] = content
        elif original[name] != content:
            raise ArithmeticError("development trace changed")
    return result
