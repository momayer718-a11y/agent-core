"""Separate, development-motivated restriction on the learned rule."""

from local import learn


def returned(arrivals, returns, actions):
    if len(returns) < len(actions):
        return 0
    return learn(arrivals, returns, actions)
