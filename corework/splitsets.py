"""All inclusion-minimal sets of columns meeting every supplied edge."""


def _patterns(width):
    # Bit s represents candidate set s. Column c belongs to candidates in
    # alternating blocks of 2**c absent, 2**c present, starting at bit zero.
    candidates = range(1 << width)
    return tuple(sum(1 << s for s in candidates if s & (1 << c))
                 for c in range(width))


_HAS = tuple(_patterns(width) for width in range(13))


def minimal(width: int, edges: list[list[int]]) -> list[list[int]]:
    """Return minimal hitting sets in length and then lexicographic order.

    An empty family has the empty solution. One empty edge prevents any
    solution. Validate every edge, including those after an empty edge.
    """
    if type(width) is not int or not 0 <= width <= 12:
        raise ValueError("width must be an integer from 0 to 12")
    if type(edges) is not list:
        raise ValueError("expected a list of edges")

    has = _HAS[width]
    possible = (1 << (1 << width)) - 1
    seen = set()
    for edge in edges:
        if type(edge) is not list:
            raise ValueError("expected a list of columns")
        key = 0
        for c in edge:
            if type(c) is not int or not 0 <= c < width:
                raise ValueError("invalid column")
            bit = 1 << c
            if key & bit:
                raise ValueError("repeated column within one edge")
            key |= bit
        if possible and key not in seen:
            seen.add(key)
            meets = 0
            for c in edge:
                meets |= has[c]
            possible &= meets

    if not possible:
        return []
    if not seen:
        return [[]]

    # At a slot s containing c, the shifted bit tests s without c.
    # Use the original family for every test, even after removing supersets.
    keep = possible
    for c, present in enumerate(has):
        keep &= ~(present & (possible << (1 << c)))

    answer = []
    while keep:
        slot = keep & -keep
        subset = slot.bit_length() - 1
        answer.append([c for c in range(width) if subset & (1 << c)])
        keep ^= slot
    answer.sort(key=lambda cols: (len(cols), cols))
    return answer
