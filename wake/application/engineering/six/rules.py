"""No calendar, clock face, partner, lane, priority, or score enters these rules.

Memory holds one tuple per previous local job. The fields are the incoming
gap, whether its predecessor's envelope was at hand on that arrival, and
time from sending to completion if the envelope has now been received.
"""


def habit(memory):
    # The first ordinary job was sent without a voluntary wait.
    if not memory or memory[0][2] is None:
        return 0
    return int(memory[0][2] >= 3)


def opportunity(memory):
    if len(memory) < 3:
        return None
    normal = memory[1][0]
    return next((k for k in range(2, len(memory)) if memory[k][0] < normal), None)


def early(memory):
    return habit(memory) if opportunity(memory) is None else 0


def envelope(memory):
    k = opportunity(memory)
    if k is not None and memory[k][1] is True:
        return 0
    return habit(memory)
