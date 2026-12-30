"""Match a personal service receipt against past jobs with the same lead."""

from local import Timing


class History(Timing):
    def __init__(self):
        super().__init__()
        self.cold_at = set()

    def shorter(self, service):
        return self.lead in self.cold_at and service < self.cold

    def remember(self, service):
        if service == self.cold:
            self.cold_at.add(self.lead)
