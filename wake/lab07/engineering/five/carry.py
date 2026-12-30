"""A one-change development follow-up. Keep the overshoot."""


def carry(limit):
    def decide(now, past):
        charge = action = 0
        for arrival, hold, finish in past:
            charge += finish - arrival - hold - 2
            if charge >= limit:
                action ^= 1
                charge -= limit
        return action

    return decide
