"""An observer gets only a local arrival and immutable local receipts.

Each receipt contains its original arrival, chosen outside wait and finish.
The scheduler never tells the observer how those numbers came about.
"""


def immediate(now, past):
    return 0


def fixed(now, past):
    return int(bool(past))


def clear(limit):
    def decide(now, past):
        charge = action = 0
        for arrival, hold, finish in past:
            charge += finish - arrival - hold - 2
            if charge >= limit:
                action ^= 1
                charge = 0
        return action

    return decide
