"""Additional observer for ordinary jobs mixed with background marks."""

from watch import Watch, serve


class Packet(Watch):
    names = ("reopen", "added", "whole", "packet")
    fields = ("lost_intersection", "whole_intersection", "live_lost", "new_lost", "new_whole")
    start = (-1, 0, 0, 0, -1, 0, 0)

    def observe(self, state, event):
        q, mode, outcome, marks = event
        if outcome != 1 or self.old[q] != 1 or (q, mode) not in self.matched:
            return state
        lost, live, new, served, whole, arrivals, completed = state
        prior = self.matched[q, mode]
        removed = prior & ~marks
        if removed:
            lost &= removed
        if lost != -1:
            live |= marks
            new |= marks & ~prior
            served |= 1 << q
        if prior != marks:
            whole &= prior
        if whole != -1:
            arrivals |= marks & ~prior
            completed |= 1 << q
        return lost, live, new, served, whole, arrivals, completed

    def notice(self, state):
        lost, live, new, served, whole, arrivals, completed = state
        return [
            lost, whole, live, new, arrivals,
            self.scope(self.common, lost & ~live) & ~served,
            self.scope(self.common, lost & ~new) & ~served,
            self.scope(self.common, whole) & ~completed,
            self.scope(self.common, whole & ~arrivals) & ~completed,
        ]


if __name__ == "__main__":
    serve(Packet)
