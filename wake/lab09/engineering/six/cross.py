"""Transfer one natural slow return to a second action, in only one direction."""

from restore import Worker


class Transfer(Worker):
    def __init__(self, rule):
        super().__init__(rule if rule in ("keep", "lock") else "type")
        self.rule = rule.removeprefix("mask_")
        self.mask = rule.startswith("mask_")
        self.consumed = False

    def receive(self, span):
        # The local memory for this class always gets the actual physical result.
        recorded = self.released and not self.consumed and span > self.base
        super().receive(span)
        if not recorded:
            return
        self.consumed = True
        # Only the additional update sees the altered value in a masked copy.
        shown = self.base if self.mask else span
        direction = "forward" if self.early else "reverse"
        if self.rule in (direction, "both") and shown > self.base:
            self.wait[1-self.which] = 1
