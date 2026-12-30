"""Find the start of the current verification span for one ticket."""

import re


_FIELDS = frozenset(("seq", "epoch", "state", "evidence"))
_DIGEST = re.compile(r"[0-9a-f]{64}")


def anchor(history: list[dict]) -> int | None:
    """Return the earliest seq still covered by the latest verification.

    Validate every observation in order, including obsolete spans. The caller
    supplies one ticket and checks completion, authority and effect identity.
    Unknown observations can preserve a candidate but never authorize reuse.
    """
    if type(history) is not list:
        raise ValueError("history must be a list")

    last_seq = last_epoch = 0
    start = prior_digest = None
    state = None
    for index, row in enumerate(history):
        if type(row) is not dict or row.keys() != _FIELDS:
            raise ValueError(f"history[{index}] must have exactly four expected fields")
        seq, epoch = row["seq"], row["epoch"]
        state, digest = row["state"], row["evidence"]
        if type(seq) is not int or seq <= last_seq:
            raise ValueError(f"history[{index}].seq must be positive and increasing")
        if type(epoch) is not int or epoch <= 0 or epoch < last_epoch:
            raise ValueError(f"history[{index}].epoch must be positive and nondecreasing")
        if type(state) is not str or state not in ("verified", "unknown", "conflict"):
            raise ValueError(f"history[{index}].state is invalid")
        if digest is None:
            if state == "verified":
                raise ValueError(f"history[{index}] lacks verified evidence")
        elif type(digest) is not str or not _DIGEST.fullmatch(digest):
            raise ValueError(f"history[{index}].evidence is invalid")

        # A change of authority cuts the span even on a missing page.
        if epoch != last_epoch or state == "conflict":
            start = prior_digest = None
        if state == "verified" and digest != prior_digest:
            start, prior_digest = seq, digest
        last_seq, last_epoch = seq, epoch

    return start if state == "verified" else None
