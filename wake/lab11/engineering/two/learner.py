"""Observation-only learner, handoff encoders and isolated prediction worker."""

import json
import sys


def learn(traces):
    """Keep every fixed direction consistent with the observed additions and removals."""
    candidates = {"oldest", "newest"}
    for trace in traces:
        prior = set()
        births = []
        for pending in trace:
            now = set(pending)
            if len(prior ^ now) != 1 or len(now) != len(pending):
                raise ValueError("Expected one ordinary change per observation")
            if now - prior:
                births.extend(now - prior)
            else:
                gone, = prior - now
                if births[0] != gone:
                    candidates.discard("oldest")
                if births[-1] != gone:
                    candidates.discard("newest")
                births.remove(gone)
            prior = now
    return sorted(candidates)


def observed_order(snapshots):
    """Read a growing backlog solely from successive visible sets."""
    prior, births = set(), []
    for snapshot in snapshots:
        current = set(snapshot)
        if not prior < current or len(current) != len(prior) + 1:
            raise ValueError("Expected a single new identity")
        births.extend(current - prior)
        prior = current
    return births


def encode(rule, kind, snapshots):
    """No future returns or simulated machine state enter this function."""
    if kind in ("now", "lex", "cold"):
        return None
    if len(rule) != 1:
        raise ValueError("Ambiguous direction")
    lineup = observed_order(snapshots)
    if rule[0] == "newest":
        lineup.reverse()
    if kind == "full":
        return lineup
    if kind in ("pair", "guard"):
        return int(lineup[-2] > lineup[-1])
    if kind == "parity":
        return sum(a > b for i, a in enumerate(lineup) for b in lineup[i+1:]) % 2
    raise ValueError("Unknown encoder")


class Reader:
    """One receiver knows the bag, a fixed learned rule and only its own note."""

    def __init__(self, rule, kind, bag, note):
        self.kind = kind
        self.direction = rule[0] if len(rule) == 1 else None
        self.old = sorted(bag)
        self.new = []
        self.bit = None
        if kind == "full":
            if sorted(note) != self.old:
                raise ValueError("Invalid full order")
            self.old = list(note)
        elif kind in ("parity", "pair", "guard"):
            if type(note) is not int or note not in (0, 1):
                raise ValueError("Not one bit")
            self.bit = note
        elif note is not None or kind not in ("now", "lex", "cold"):
            raise ValueError("Unexpected memory")

    def ask(self, arrivals):
        self.new.extend(arrivals)
        if self.kind == "lex":
            return min(self.old + self.new)
        if len(self.old) + len(self.new) == 1:
            return (self.old or self.new)[0]
        if self.kind == "now" or not self.direction:
            return None
        if self.direction == "newest" and self.new:
            return self.new[-1]
        if not self.old:
            return self.new[0]
        if self.kind == "full" or len(self.old) == 1:
            return self.old[0]
        if len(self.old) == 2 and self.bit is not None:
            return self.old[self.bit]
        return None

    def reveal(self, removed):
        # A contradiction can be observed on a turn without a point prediction.
        if self.kind == "guard" and self.direction and len(removed) == 1:
            forced = self.ask(())
            if (forced is not None and forced != removed[0]) or (
                    forced is None and removed[0] not in self.old):
                self.direction = None
        if self.kind == "parity" and sum(k in self.old for k in removed) >= 2:
            self.bit = None
        for item in removed:
            if item in self.old:
                if self.kind == "parity" and self.bit is not None:
                    self.bit ^= self.old.index(item) % 2
                self.old.remove(item)
            else:
                self.new.remove(item)


def serve():
    # Each request either starts independent readers, asks for all predictions,
    # or reveals only what disappeared since the last observation.
    readers = []
    for line in sys.stdin:
        op, value = json.loads(line)
        if op == "start":
            rule, kind, bag, notes = value
            readers = [Reader(rule, kind, bag, note) for note in notes]
        elif op == "ask":
            print(json.dumps([r.ask(value) for r in readers], separators=(",", ":")), flush=True)
        elif op == "reveal":
            for reader, lost in zip(readers, value, strict=True):
                reader.reveal(lost)
        else:
            raise ValueError("Bad protocol")


if __name__ == "__main__":
    serve()
