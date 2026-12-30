"""Freeze the evidence window at the first successful change of marks."""

from watch import Watch, serve


class Window(Watch):
    names = Watch.names + ("live", "reopen", "lifetime")
    fields = ("candidate", "active_since", "served_since", "ever_active")
    start = (-1, 0, 0, 0, 0)

    def observe(self, state, event):
        candidate, reactive = super().observe(state[:2], event)
        active, served, ever = state[2:]
        query, _, outcome, marks = event
        if outcome == 1:
            ever |= marks
            if candidate != -1:
                active |= marks
                served |= 1 << query
        return candidate, reactive, active, served, ever

    def notice(self, state):
        candidate, reactive, active, served, ever = state
        _, wide, common, _ = super().notice(state[:2])
        live = self.scope(self.common, candidate & ~active)
        lifetime = self.scope(self.common, candidate & ~ever)
        return [candidate, active, served, ever, wide, common, reactive, live, live & ~served, lifetime]


if __name__ == "__main__":
    serve(Window)
