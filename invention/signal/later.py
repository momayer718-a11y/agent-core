"""Second wave for source-compiled observations. No code from the entrants."""

from random import Random

from .channel import permitted
from .check_request import consultation, grade
from .plan import BITS, LAWS, archive, build, fresh

MASKS = tuple(f"change-{i}" for i in range(1, 16) if i != 12)
TESTS = (*LAWS, "both", "trio", "four", "ordering", *MASKS)


def unseen():
    pool = []
    rng = Random(377199)
    for n in range(1, 6):
        for i in range(240):
            flags = tuple(
                BITS[rng.randrange(32)] if i % 2 else BITS[2 * rng.randrange(16)]
                for _ in range(n)
            )
            delays = (1, 2, 5, 8, 10) if i % 3 else (0, 5, 6, 9, 11)
            h = (None, 4, 10, 11, None, None, None)[i % 7]
            for arrangement in (flags, flags[::-1]):
                pool.append(
                    build(
                        600,
                        11 + i % 10,
                        h,
                        tuple(zip(delays[:n], arrangement, strict=True)),
                        i % 5 == 0,
                    )
                )
    for a in BITS:
        for b in BITS:
            pool.append(build(711, 12, None, ((1, a), (3, b))))
    result = tuple(dict.fromkeys(pool))
    if set(result) & (set(fresh()) | {(t, f) for t, f, _ in archive()}) or not all(
        permitted(*x) for x in result
    ):
        raise AssertionError("bad trial set")
    return result


def desk(t, f, law):
    if law in (*LAWS, "both", "trio"):
        return consultation(t, f, law)
    now, rows = t
    start = min(at for k, at in rows if k == "C")
    if now <= start + 10 or any(k == "H" and at <= start + 10 for k, at in rows):
        return False
    pairs = [
        (at, x)
        for (k, at), x in zip(rows, f, strict=True)
        if k == "A" and at <= start + 10
    ]
    if not pairs:
        return True
    if law == "ordering":
        first = min(at for at, x in pairs)
        return not any(x[4] and at == first for at, x in pairs)
    if any(x[4] for _, x in pairs):
        return False
    if law == "four":
        return len(pairs) < 4
    mask = int(law.split("-")[1])
    return all(len({x[i] for _, x in pairs}) == 1 for i in range(4) if mask >> i & 1)


def independent(t, f, law):
    if law in (*LAWS, "both", "trio"):
        return grade(t, f, law)
    now, rows = t
    end = min(at for k, at in rows if k == "C") + 10
    if now <= end:
        return False
    stream = sorted(
        (at, k, x)
        for (k, at), x in zip(rows, f, strict=True)
        if at <= end and k in ("A", "H")
    )
    if any(k == "H" for _, k, x in stream):
        return False
    if law == "ordering":
        return all(at != stream[0][0] or not x[4] for at, _, x in stream)
    if any(x[-1] for _, _, x in stream):
        return False
    if law == "four":
        return len(stream) <= 3
    code = int(law.split("-")[1])
    return (
        len({sum(2**i for i, b in enumerate(x) if b) & code for _, _, x in stream}) < 2
    )
