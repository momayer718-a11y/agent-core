"""Only past receipts, a pressure limit and one selected cart instrument."""

import sys


def tag(pattern, device):
    result = 3 * pattern.count("1")
    if device == "middle":
        result += int(pattern[1])
    if device == "dial":
        result += (int(pattern[1]) + 2 * int(pattern[2])) % 3
    return format(result, "x")


class Reader:
    def __init__(self, device, limit):
        self.instrument = device
        self.limit = limit
        self.pool = 3
        self.pending = 0
        self.filled = ""

    def pre(self):
        code = ("!", "a", "b", ".")[self.pool]
        return code.upper() if self.pending >= self.limit else code

    def take(self, q, message):
        self.pending += int(q) - int(message[0])
        self.filled += message[0]
        if len(self.filled) < 3:
            if message[1:] != "--":
                raise ValueError("early cart")
            return
        expected = tag(self.filled, self.instrument)
        if message[1] != expected:
            self.pool &= 2
        if message[2] != expected:
            self.pool &= 1
        self.filled = ""


def serve():
    device, threshold = sys.stdin.readline().split()
    if device not in ("plain", "middle", "dial"):
        raise ValueError("unknown instrument")
    phase = "empty"
    for row in sys.stdin:
        op, data = row[0], row[1:].rstrip("\n")
        if op == "N" and phase in ("empty", "next"):
            group = [Reader(device, int(threshold)) for _ in range(int(data))]
            phase, result = "next", "ok"
        elif op == "P" and phase == "next" and not data:
            phase, result = "wait", "".join(r.pre() for r in group)
        elif op == "Q" and phase == "wait" and len(data) == len(group):
            requests = data
            phase, result = "end", "ok"
        elif op == "R" and phase == "end" and len(data) == 3 * len(group):
            for i, reader in enumerate(group):
                reader.take(requests[i], data[3*i:3*i+3])
            phase, result = "next", "ok"
        else:
            raise ValueError("wrong message order")
        print(result, flush=True)
    if phase != "next":
        raise ValueError("interrupted")


if __name__ == "__main__":
    serve()
