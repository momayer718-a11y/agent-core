"""Account separately for posting interruptions, natural timing and later actions."""

from book import csv_text
from world import receipt, require


FIELDS = ("id arm rule old advance other cycle phase period first maintenanceF maintenanceP "
          "past_max event_max later_max later_known_max end_delta later_lagF later_lagP "
          "later_count").split()
PAIR = ("id rule old advance other cycle phase period first hit cost_clean lag_clean "
        "through lifetime known_clean surcharge same_action").split()


def changes(actual, control, j):
    return max(receipt(a[j]) - receipt(b[j]) for a, b in zip(actual, control))


class Charges:
    def __init__(self):
        self.risks = {}
        self.site_rows = []
        self.ids = set()

    def collect(self, c, days, trials, run, calendar):
        require(c not in self.ids, "duplicate schedule")
        i = len(self.ids)
        self.ids.add(c)
        f = 1 - c.first
        for side in (0, 1):
            cases = trials[side]
            keep = cases["keep"]
            no_pause = run(c._replace(cycle=0, phase=0), days[side], "keep")
            no_old = run(c, calendar(c._replace(old=0), side), "keep")
            no_event = run(c, calendar(c._replace(advance=0), side), "keep")
            burden = []
            for s in (f, c.first):
                require(all(x.done == y.done and x.arrive == y.arrive
                            for x, y in zip(keep[s], no_pause[s])), "work from closure")
                burden.append(sum(receipt(x) - receipt(y)
                                  for x, y in zip(keep[s], no_pause[s])))
                require(burden[-1] >= 0, "negative maintenance cost")
                require(all(x == y for j, (x, y) in enumerate(zip(keep[s], no_old[s])) if j != 7),
                        "calibration spillover")
            past = changes(keep, no_old, 7)
            pulse = changes(keep, no_event, c.event)
            for name, line in cases.items():
                after = range(c.event + 1, len(line[0]))
                lag = max(changes(line, keep, j) for j in after)
                known = max(x.known - y.known for a, b in zip(line, keep)
                            for x, y in zip(a[c.event + 1:], b[c.event + 1:]))
                wait_delta = [sum(receipt(line[s][j]) - receipt(keep[s][j]) for j in after)
                              for s in (f, c.first)]
                later = sum(receipt(line[s][j]) > receipt(keep[s][j]) for s in (0, 1) for j in after)
                end = max(w[-1].known for w in line) - max(w[-1].known for w in keep)
                same = int(line == cases["floor"])
                self.risks[i, side, name] = past, pulse, lag, known, sum(burden), same
                self.site_rows.append([i, side, name, c.old, c.advance, c.other, c.cycle, c.phase,
                                       c.period, c.first, *burden, past, pulse, lag, known, end,
                                       *wait_delta, later])

    def account(self, records, pairs):
        require(len(records) == 2 * len(self.ids), "missing board")
        summary = []
        for r in pairs:
            both = [self.risks[r["id"], arm, r["rule"]] for arm in (0, 1)]
            through = int(r["lag_clean"] and all(v[2] <= 0 for v in both))
            lifetime = int(through and all(v[0] <= 0 for v in both))
            known = int(r["lag_clean"] and all(v[3] <= 0 for v in both))
            charge = sum(v[4] for v in both)
            same = int(all(v[5] for v in both))
            summary.append([*(r[k] for k in PAIR[:12]), through, lifetime, known, charge, same])
        return {"charges": csv_text(FIELDS, self.site_rows), "safety": csv_text(PAIR, summary)}
