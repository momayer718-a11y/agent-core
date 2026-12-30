"""One anonymous controller. Input times are relative to the current arrival.

Each row is (previous arrival minus now, chosen wait, completion minus send).
An experimentally hidden return is None. No peer or apparatus values enter.
"""


def choose(history, threshold=1, *, accept_normal=False):
    if len(history) < 2:
        return 0
    ordinary = history[0][2]
    if history[1][2] <= 3*ordinary:
        return 0
    if threshold is None or len(history) == 2:
        return 1
    first = history[1][0]
    step = history[2][0]-first
    credit = 0
    for i in range(2, len(history)):
        arrived, waited, elapsed = history[i]
        if elapsed is None:
            continue
        if elapsed > ordinary:
            credit = 0
        elif waited and elapsed == ordinary:
            early = first+(i-1)*step-arrived == 1
            if early or accept_normal:
                credit += 1
    return int(credit < threshold)
