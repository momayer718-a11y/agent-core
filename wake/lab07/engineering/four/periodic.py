"""Unknown recurring exterior process against four types of local delivery."""

from observer import Observer, predictions, serve


def agreed(answers):
    return next(iter(answers)) if len(answers) == 1 else -1


class Periodic(Observer):
    methods = ("local", "repeat", "open")

    def __init__(self, calibration):
        super().__init__(calibration)
        self.allowed = 15
        self.periodic = True
        self.table = {}

    def learn(self, i, when):
        key = (i % 12, self.jobs[i])
        duration = when - 4 * i
        if self.table.setdefault(key, duration) != duration:
            self.periodic = False

    def forecast(self, index, q):
        s = self.idle[q]
        values = predictions(s + self.z[0], s + self.z[1], s)
        direct = {v for i, v in enumerate(values[:4]) if self.allowed & (1 << i)}
        observed = self.table.get((index % 12, q))
        # An independent exterior may be timely or late (codes 0 or 4).
        recurring = set(direct)
        if self.periodic:
            recurring.update({0, 4} if observed is None else {4 * (observed > 5)})
        return agreed(direct), agreed(recurring), agreed(direct | {0, 4})

    def issue(self, tick, events):
        self.receive(tick, events)
        if 4 * self.advanced != tick:
            raise ValueError("incomplete demand history")
        for i, tag, when, _, _ in events:
            if tag == "take":
                self.learn(i, when)
        a, b = [self.forecast(tick // 4, q) for q in (0, 1)]
        return [self.allowed | (16 if self.periodic else 0), *self.z, *self.latest, *self.busy,
                *(v for pair in zip(a, b, strict=True) for v in pair)]


if __name__ == "__main__":
    serve(Periodic)
