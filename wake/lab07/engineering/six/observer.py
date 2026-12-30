"""The old habit. Only a common wait length and local relative rows are inputs."""


def habit(wait, view):
    """First try once after a slower second receipt. Retain only a strict gain."""
    if len(view) < 2:
        return 0
    first, second = view[0][3], view[1][3]
    if first is None or second is None or second <= first:
        return 0
    if len(view) == 2:
        return wait
    third = view[2][3]
    return wait if third is not None and third < min(first, second) else 0
