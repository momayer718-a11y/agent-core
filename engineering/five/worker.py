"""One synthetic stream. Each input line is an arrival or a local completed duration."""

import sys


def decide(memory):
    if len(memory) < 4:
        return 0
    elapsed = [total - waited for waited, total in memory]
    if max(elapsed) - elapsed[-1] < elapsed[-1] - min(elapsed):
        return 1 - memory[-1][0]
    return memory[-1][0]


def run():
    memory = []
    pending = False
    for line in sys.stdin:
        if line == "arrival\n":
            assert not pending
            print(decide(memory), flush=True)
            pending = True
        else:
            assert pending
            outside, total = map(int, line.split())
            assert outside in (0, 1) and total > outside
            memory = memory[-15:] + [(outside, total)]
            pending = False
    assert not pending


if __name__ == "__main__":
    run()
