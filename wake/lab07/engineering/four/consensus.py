"""Question-specific agreement, with and without modeled completion times."""

from observer import Observer, serve


def shared(mask, candidates):
    answers = {x for i, x in enumerate(candidates) if mask & (1 << i)}
    return next(iter(answers)) if len(answers) == 1 else -1


class Consensus(Observer):
    methods = Observer.methods + ("concur", "infer")

    def __init__(self, calibration):
        super().__init__(calibration)
        self.modeled = 31
        self.previous = {}

    def receive(self, tick, events):
        super().receive(tick, events)
        # Never infer a negative observation from silence. Use only arrived
        # outside events, and the estimated state saved at that job's start.
        for i, tag, when, _, _ in events:
            if tag != "take":
                continue
            s = self.idle[self.jobs[i]]
            l, r = self.previous[i]
            a, b = s + l, s + r
            times = (a, b, min(a, b), max(a, b), s)
            self.modeled &= sum(1 << j for j, duration in enumerate(times) if 4 * i + duration == when)
        self.previous[tick // 4] = tuple(self.z)

    def decide(self, alternatives):
        return super().decide(alternatives) + [shared(self.allowed, alternatives),
                                               shared(self.modeled, alternatives)]


if __name__ == "__main__":
    serve(Consensus)
