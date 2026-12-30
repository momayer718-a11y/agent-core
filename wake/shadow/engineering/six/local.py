"""A local timer and the habit acquired on the second expensive return."""


class Timing:
    """Each instance sees personal arrivals and service durations only."""

    def __init__(self):
        self.number = 0
        self.cold = self.period = None
        self.pausing = False
        self.tried = False

    def arrival(self, since_first):
        if self.number == 1:
            self.period = since_first
        self.lead = self.number * (self.period or 0) - since_first
        self.number += 1
        self.wait = 3 if self.pausing else 0
        return self.wait

    def shorter(self, service):
        return self.lead == 1 and service < self.cold

    def remember(self, service):
        pass

    def receipt(self, service):
        if service is None:
            return
        if self.cold is None:
            self.cold = service
        elif self.wait == 0:
            if service > self.cold + 3:
                self.pausing = True
        else:
            if self.tried and self.shorter(service):
                self.pausing = False
            self.remember(service)
            self.tried = True


class Keep(Timing):
    def shorter(self, service):
        return False
