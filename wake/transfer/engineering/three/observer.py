"""Isolated history reader. Input is old tapes or a frozen empirical graph, then prefixes."""

import json
import sys

SYMBOL = {ch: i for i, ch in enumerate("0123456789abcdefghijklmnopqrstuv")}


def trie(tapes):
    # An edge stores the combined observed receipt and the next history index.
    table = [[None] * 4]
    for tape in tapes:
        x = 0
        for symbol in tape:
            q, r = divmod(SYMBOL[symbol], 8)
            if table[x][q] is None:
                table[x][q] = [r, len(table)]
                table.append([None] * 4)
            p, x = table[x][q]
            if p != r:
                raise ValueError("conflicting old tapes")
    return table


def move(table, options, q, receipt, use_gauge):
    # Cost zero or one. Keep the cost-one layer even when cost zero fits so far.
    reached = {}
    for node, cost in options.items():
        for action, (seen, target) in enumerate(table[node]):
            new = cost + (q != action)
            if new > 1 or (seen != receipt if use_gauge else seen//4 != receipt//4):
                continue
            if new < reached.get(target, 2):
                reached[target] = new
    return reached


def nearest(paths):
    if not paths:
        return ()
    cost = min(paths.values())
    return tuple(node for node in paths if paths[node] == cost)


class Reader:
    def __init__(self, table, horizon, unrestricted):
        self.table = table
        self.horizon = horizon
        self.unrestricted = unrestricted
        self.cache = {}
        self.active = {"": (0, {0: 0}, {0: 0}, {0})}
        self.depth = 0

    def advance(self, prefix):
        nominal, full, primary, free = self.active[prefix[:-1]]
        q, observed = divmod(SYMBOL[prefix[-1]], 8)
        x = self.table[nominal][q][1]
        full = move(self.table, full, q, observed, True)
        primary = move(self.table, primary, q, observed, False)
        if self.unrestricted:
            free = {z for node in free for r, z in self.table[node] if r == observed}
        return x, full, primary, free

    def split(self, a, b, depth):
        if a == b:
            return 0, 0, ""
        key = a, b, depth
        if key in self.cache:
            return self.cache[key]
        now = soon = 0
        words = []
        for i, ((r, x), (s, z)) in enumerate(zip(self.table[a], self.table[b], strict=True)):
            if r//4 != s//4:
                now |= 1 << i
                words.append(str(i))
            elif depth > 1:
                _, tail, word = self.split(x, z, depth-1)
                soon |= tail
                if word:
                    words.append(str(i)+word)
        witness = min(words, key=lambda w: (len(w), w), default="")
        result = now, now | soon, witness
        self.cache[key] = result
        return result

    def risks(self, nominal, possible, depth):
        now = soon = 0
        words = []
        for x in possible:
            one, many, word = self.split(nominal, x, depth)
            now |= one
            soon |= many
            if word:
                words.append(word)
        return now, soon, min(words, key=lambda w: (len(w), w), default="-")

    def advise(self, value, remaining):
        x, full, primary, free = value
        y = sum((r//4) << q for q, (r, z) in enumerate(self.table[x]))
        one, three, witness = self.risks(x, nearest(full), min(3, remaining))
        mute = self.risks(x, nearest(primary), 1)[0]
        result = [y, one, three, mute, int(not full), int(not primary), witness]
        if self.unrestricted:
            result.extend((self.risks(x, free, 1)[0], int(not free)))
        return result

    def batch(self, logs):
        if self.depth:
            self.active = {log: self.advance(log) for log in logs}
        self.depth += 1
        return [self.advise(self.active[s], self.horizon-self.depth+1) for s in logs]


if __name__ == "__main__":
    config = json.loads(sys.stdin.readline())
    if "old" in config:
        reader = Reader(trie(config["old"]), 6, False)
    else:
        reader = Reader(config["graph"], 12, True)
    for packet in sys.stdin:
        print(json.dumps(reader.batch(json.loads(packet)), separators=(",", ":")), flush=True)
