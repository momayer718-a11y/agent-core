"""Conservative receipt times for a local history and its current decision."""

__all__ = ["certify"]

_MAX = (1 << 63) - 1


def certify(stamps: list) -> list:
    """Return [arrival evidence ready, decision evidence ready] for each row.

    Each row gives the receipt times of arrive, wait, send, done and known.
    All earlier rows must be complete. No ordering of receipt times is assumed.
    A missing field blocks every prefix that includes it, even when later fields
    have arrived. Keep validating the entire input after any gap.
    """
    if type(stamps) is not list:
        raise ValueError("expected a list of rows")
    output = []
    ready = 0
    for row in stamps:
        if type(row) is not list or len(row) != 5:
            raise ValueError("expected five receipt times")
        pair = []
        for index, stamp in enumerate(row):
            if stamp is None:
                ready = None
            elif type(stamp) is not int or not 0 <= stamp <= _MAX:
                raise ValueError("expected a receipt time or None")
            elif ready is not None and stamp > ready:
                ready = stamp
            if index < 2:
                pair.append(ready)
        output.append(pair)
    return output
