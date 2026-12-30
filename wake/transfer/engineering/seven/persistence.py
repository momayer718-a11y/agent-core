"""Follow a one-job exception and its exact matched continuation."""

from collections import namedtuple
from functools import cache

from yard import BEFORE, COST, TAIL, phase


Result = namedtuple("Result", "nowA nowB nowC nowD merge transient period actions times "
                    "worse preA preB preC preD loopA loopB loopC loopD")


def compare(route, old, new):
    u, v = COST[route][old], COST[route][new]
    diff = tuple(y-x for x, y in zip(u, v))
    up = sum(bit for bit, n in zip((8, 4, 2, 1), diff) if n > 0)
    change = sum(bit for bit, n in zip((8, 4, 2, 1), diff) if n)
    return diff, up, change


compare = cache(compare)


def moves(route, day):
    codes = phase(route, day)[4:]
    table = []
    for left, x in enumerate(codes):
        for right, y in enumerate(codes):
            delta, upward, different = compare(route, x, y)
            table.append((4*TAIL[x]+TAIL[y], left ^ right, different, upward, delta))
    return table


moves = cache(moves)


class Pair:
    """Compare a release and retention, then leave A at its default forever."""

    def __init__(self, route, dates):
        self.route, self.dates = route, dates
        self.period = (len(dates)-6)//3
        self.start = len(dates)-self.period
        self.cycle = [moves(route, day) for day in dates[self.start:]]
        self.memo = {}

    def follow(self, when, previous_code):
        before = BEFORE[previous_code]
        key = when, before
        if key not in self.memo:
            self.memo[key] = self.compute(when, before)
        return self.memo[key]

    def compute(self, when, before):
        day = self.dates[when]
        at = phase(self.route, day)
        k, pulse = at[before+4], at[before]
        now, worse, _ = compare(self.route, k, pulse)
        actions = times = 0
        path, seen = [], {}
        pair = 4*TAIL[k]+TAIL[pulse]
        merge = -1
        for step in range(16*self.period+1):
            pos = (when+1+step-self.start) % self.period
            marker = 16*pos+pair
            if marker in seen:
                head = seen[marker]
                break
            if step == 16*self.period:
                raise ValueError("undecided continuation")
            seen[marker] = step
            jump = self.cycle[pos][pair]
            path.append(jump)
            if merge < 0 and jump[1] == 0:
                merge = step+1
            pair = jump[0]
        before_loop, during = list(now), [0]*4
        for i, (_, changed, payment, up, delta) in enumerate(path):
            worse |= up
            dest = before_loop
            if i >= head:
                dest = during
                actions |= changed
                times |= payment
            if payment:
                for j in range(4):
                    dest[j] += delta[j]
        if bool(actions) != (merge < 0):
            raise ValueError("inconsistent meeting")
        return Result(*now, merge, head, len(path)-head, actions, times,
                      worse, *before_loop, *during)


def interpret(out):
    good = out.nowA < 0 and out.nowB <= 0
    harm = out.loopC > 0 or out.loopD > 0
    shield = good and not (out.worse & 12)
    return dict(now_good=good, forever_upstream=shield,
                upstream_then_harm=shield and harm,
                hidden_on_day=good and harm and max(out.nowC, out.nowD) <= 0,
                merged=out.merge >= 1, next_same=out.merge == 1,
                late_merge=out.merge > 1, persists=bool(out.actions),
                invisible=bool(out.actions) and not out.times,
                episodic=bool(out.times & 3) and out.loopC == out.loopD == 0,
                risky=harm, c_up=out.loopC > 0, d_up=out.loopD > 0,
                c_down=out.loopC < 0, d_down=out.loopD < 0,
                loop_up=sum(out[-4:]) > 0, loop_down=sum(out[-4:]) < 0,
                prefix_up=sum(out[-8:-4]) > 0, prefix_down=sum(out[-8:-4]) < 0,
                a_return_cost=bool(out.worse & 8))
