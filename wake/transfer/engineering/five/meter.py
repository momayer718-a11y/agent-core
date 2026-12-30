"""One process. No clock reads, scheduler, partner inputs or outcome scores."""


class Meter:
    def __init__(self):
        self.last = None
        self.balances = {}

    def bin_for(self, arrival):
        return 0

    def choose(self, arrival):
        key = self.bin_for(arrival)
        return int(self.balances.get(key, 0) >= 5)

    def receive(self, arrival, submitted, completed):
        key = self.bin_for(arrival)
        charged = completed - submitted - 1
        if charged < 0 or submitted - arrival not in (0, 1):
            raise ValueError("invalid local service")
        remaining = max(0, self.balances.get(key, 0) - 5*(submitted-arrival))
        self.balances[key] = remaining + charged
        self.last = arrival

    def copy(self, erase=False):
        other = type(self)()
        other.last = self.last
        if not erase:
            other.balances = self.balances.copy()
        return other

    def signature(self, boundary):
        return (self.last-boundary, tuple(sorted(self.balances.items())))
