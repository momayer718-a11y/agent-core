"""Separate decision process. No machine, gate or scoring inputs."""

import json
import sys

METHODS = ("match", "recent", "most")


def choose(x, y):
    return 0 if x == y else (1 if x > y else 2)


class Observer:
    def __init__(self, model):
        self.limit = model["pressure"]
        self.rules = model["rules"]
        self.pools = [3] * len(self.rules)
        self.due = [{} for _ in self.rules]
        self.stamps = [-1, -1]
        self.returns = [0, 0]
        self.orders = 0
        self.t = 0

    def encode(self, mask):
        if mask == 3:
            return "."
        if mask == 0:
            return "!"
        selected = "ab"[mask - 1]
        if self.orders - self.returns[mask - 1] >= self.limit:
            return selected.upper()
        return selected

    def codes(self):
        mask = 0
        for pool in self.pools:
            mask |= pool
        recent = choose(*self.stamps)
        most = choose(*self.returns)
        return self.encode(mask) + self.encode(recent or 3) + self.encode(most or 3)

    def compare(self, rule, side, expected, actual):
        if expected != actual:
            self.pools[rule] &= ~(1 << side)

    def observe(self, request, packet):
        self.orders += int(request)
        outside = int(packet[0])
        for k, (period, phase, lag) in enumerate(self.rules):
            stamp = self.t + lag + (phase - self.t) % period
            self.due[k][stamp] = self.due[k].get(stamp, 0) + outside
        if packet[1:] != "---":
            event = int(packet[1])
            if not 0 <= event <= self.t:
                raise ValueError("future event")
            for i, value in enumerate(map(int, packet[2:])):
                if value:
                    self.stamps[i] = max(self.stamps[i], event)
                self.returns[i] += value
                for k in range(len(self.rules)):
                    self.compare(k, i, self.due[k].get(event, 0), value)
        self.t += 1


def serve(cls):
    model = json.loads(sys.stdin.readline())
    phase = "new"
    for line in sys.stdin:
        op, data = line[0], line[1:].rstrip("\n")
        if op == "N" and phase in ("new", "ready") and int(data) > 0:
            observers = [cls(model) for _ in range(int(data))]
            phase, reply = "ready", "ok"
        elif op == "P" and phase == "ready" and not data:
            reply = "".join(o.codes() for o in observers)
            phase = "pre"
        elif op == "Q" and phase == "pre" and len(data) == len(observers) and not set(data) - set("01"):
            requests = data
            phase, reply = "current", "ok"
        elif op == "R" and phase == "current" and len(data) == 4 * len(observers):
            for i, obs in enumerate(observers):
                obs.observe(requests[i], data[4*i:4*i+4])
            phase, reply = "ready", "ok"
        else:
            raise ValueError("out of order or malformed")
        print(reply, flush=True)
    if phase != "ready":
        raise ValueError("interrupted")


if __name__ == "__main__":
    serve(Observer)
