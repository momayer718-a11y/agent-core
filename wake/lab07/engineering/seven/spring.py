"""Only gauge readings and already returned local records enter the spring."""


class Spring:
    """Latch the old wait after an overload. Overrides last for one job."""

    def __init__(self, width, wait, ordinary):
        self.width = width
        self.wait = wait
        self.ordinary = ordinary
        self.engaged = False

    def receive(self, pins, delay, air, spent):
        if spent > self.ordinary:
            self.engaged = True
        self.impress(pins, 2 * air - delay)

    def impress(self, pins, impulse):
        pass

    def cancel(self, pins):
        return False

    def choose(self, pins):
        return self.wait if self.engaged and not self.cancel(pins) else 0


class Linear(Spring):
    def __init__(self, width, wait, ordinary):
        super().__init__(width, wait, ordinary)
        self.pull = [0] * width

    def impress(self, pins, impulse):
        for j, v in enumerate(pins):
            self.pull[j] += v * impulse

    def cancel(self, pins):
        return sum(p * x for p, x in zip(self.pull, pins, strict=True)) > 0
