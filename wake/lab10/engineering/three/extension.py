"""Two flow rules with different release times, plus a known-capacity count."""

from observer import Memory, serve


ADDED = ("until_empty", "until_move", "inventory")


class Extended(Memory):
    def __init__(self, models):
        super().__init__(models)
        self.flow = models["flow"]
        self.sticky = 0
        self.brief = 0
        self.debt = [0, 0, 0]

    def before(self):
        full = sum(1 << i for i, n in enumerate(self.debt) if n == 3)
        return (*super().before(), self.sticky, self.brief, full)

    def observe(self, query, data):
        clear, partial = int(data[1]), int(data[2])
        for i, v in enumerate("ABC"):
            bit = 1 << i
            key = str(int(bool(self.count[i]))) + str(int(query == v))
            if clear & bit:
                self.sticky &= ~bit
                self.brief &= ~bit
            elif partial & bit:
                self.brief &= ~bit
            elif key in self.flow[v]:
                self.sticky |= bit
                self.brief |= bit

            # This control assumes a capacity of three and unit partial returns.
            self.debt[i] = min(3, self.debt[i] + int(query == v))
            if clear & bit:
                self.debt[i] = 0
            elif partial & bit:
                self.debt[i] -= 1
                if self.debt[i] < 0:
                    raise ValueError("inconsistent partial return")
        super().observe(query, data)


if __name__ == "__main__":
    serve(Extended, 3)
