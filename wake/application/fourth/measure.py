"""Outcome accounting, independent of how a decision was obtained."""
from collections import Counter
from station import NAMES, fee


def metrics(reads, decision, requests, receipts):
    first = Counter(name for origin, name in receipts if origin != "retry")
    final = Counter(name for _, name in receipts)
    missing = sum(final[n] == 0 for n in NAMES)
    extra = sum(max(0, final[n] - 1) for n in NAMES)
    unknown = decision.count("?")
    wrong = sum(state != "?" and final[n] != 1 for n, state in zip(NAMES, decision, strict=True))
    return dict(batches=1, actual_ok=int(not (missing or extra)),
                resolved=int(not (missing or extra or unknown)), requests=len(requests),
                repeated=sum(first[n] > 0 for n in requests),
                extra=extra, missing=missing, wrong=wrong, unknown=unknown,
                unresolved_batches=int(bool(unknown)), duplicate_batches=int(bool(extra)),
                short_batches=int(bool(missing)), reads=len(reads),
                observation_cost=fee(reads, ""), send_cost=2 * len(requests),
                cost=fee(reads, requests))


def totals(rows):
    result = Counter()
    for row in rows:
        result.update(row["metrics"])
    return dict(result)
