"""Hypothesis to test on the four-stage family. Not part of catalog discovery."""


def advance(total: int, stock: int, recent: tuple[int, int, int], request: int):
    """One tick from a reachable boundary state. Prior output symbols are oldest first."""
    incoming = sum(symbol >> 1 for symbol in recent)
    outgoing = sum(symbol & 1 for symbol in recent)
    take = bool(request & 2) and total - stock > outgoing
    give = bool(request & 1) and stock > incoming
    reply = 2 * take + give
    return reply, stock + take - give, (recent[1], recent[2], reply)
