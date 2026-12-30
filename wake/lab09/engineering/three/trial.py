"""Run the two decision cuts before asking the device for the result.

The receiving interpreter is handed frozen rules, new arrivals and, only in
phase two, request identities. Each reply is recorded before the next step.
"""

from contextlib import contextmanager
from csv import writer
from hashlib import sha256
from io import StringIO
import json
import subprocess
import sys

import machines

METHODS = ("rank", "latest", "row", "partial", "joint")
ALL = ("keep", "feedback", *METHODS, "backfill")


def pack(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def sheet(head, body):
    buf = StringIO()
    out = writer(buf, lineterminator="\n")
    fields = head.split()
    out.writerow(fields)
    for row in body:
        assert len(row) == len(fields)
        out.writerow(row)
    return buf.getvalue()


def notes(value):
    return json.dumps(value, indent=2, sort_keys=True)+"\n"


@contextmanager
def receiver():
    with subprocess.Popen([sys.executable, "-B", "-S", "monitor.py"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as child:
        def ask(message):
            child.stdin.write(pack(message)+"\n")
            child.stdin.flush()
            line = child.stdout.readline()
            if not line:
                raise ValueError("missing monitor response")
            return json.loads(line)
        try:
            yield ask
        finally:
            child.stdin.close()
            if child.wait() != 0:
                raise RuntimeError("monitor failed")


class Journal:
    """Append immutable byte receipts in memory. Publish a digest per step."""
    def __init__(self):
        self.rows = []
        self.previous = bytes(32)

    def append(self, r, phase, payload):
        receipt = pack([r, phase, payload]).encode("ascii")
        self.previous = sha256(self.previous+receipt).digest()
        self.rows.append((r, phase, len(receipt), self.previous.hex()))


def collect(stage, device):
    groups = list(machines.streams(stage))
    episodes = list(machines.episodes(stage, groups))
    if len(groups) != 304 or len(episodes) != 2688:
        raise ValueError("wrong design size")
    live = machines.updates(stage, device, groups)
    log = Journal()
    old = machines.old_work(device)
    plans = [[""]*len(METHODS) for _ in groups]
    post = [0]*len(episodes)
    retired = [""]*len(episodes)
    outcomes = [[] for _ in episodes]
    arrivals, all_events = [], []
    with receiver() as train:
        frozen = train({"fit": old})
    log.append(0, "fit", [old, frozen])
    with receiver() as observer:
        start = {"start": frozen, "count": len(groups)}
        methods = observer(start)
        assert tuple(methods) == METHODS
        log.append(0, "start", [start, methods])
        for r in range(1, 13):
            q = None
            for phase in (0, 1):
                cut = 3*r+phase
                batch = sorted(row for row in arrivals if row[4] < cut)
                arrivals = [row for row in arrivals if row[4] >= cut]
                packet = {"cut": cut, "arrivals": batch}
                if phase:
                    # No request of this round is selected until the first receipt.
                    q = machines.questions(stage, r)
                    packet["requests"] = q
                answer = observer(packet)
                log.append(r, ("pre", "spot")[phase], [packet, answer, post])
                for record, choices in zip(plans, answer, strict=True):
                    for m, mask in enumerate(choices):
                        record[m] += str(mask)
            # Only now are the outcomes obtained and the feedback baseline advanced.
            values = next(live)
            observed = []
            for k, (slot, mode, target, j, perm) in enumerate(episodes):
                i = q[perm]
                retired[k] += str(post[k])
                value = values[slot][i] + int(mode == "hidden" and r > j and i == target)
                observed.append(value)
                outcomes[k].append(value)
                proposal = frozen[i]["proposal"]
                if proposal is not None and value != proposal:
                    post[k] |= 1 << i
            log.append(r, "reveal", observed)
            current = next(live)
            arrivals.extend(current)
            all_events.extend(current)

    # Illegal comparator, run separately only after every actual decision.
    fake = [""]*len(groups)
    with receiver() as late:
        assert late(start) == methods
        for r in range(1, 13):
            for phase in (0, 1):
                cut = 3*r+phase
                moved = [] if phase else sorted(
                    (s, i, c, tick, tick, v)
                    for s, i, c, tick, seen, v in all_events if tick == cut-1)
                selections = late({"cut": cut, "arrivals": moved})
                for k, values in enumerate(selections):
                    fake[k] += str(values[-1])

    histories = [(k, *g, *plans[k], fake[k]) for k, g in enumerate(groups)]
    series = [(k, *e, ".".join(map(str, outcomes[k])), retired[k]+str(post[k]))
              for k, e in enumerate(episodes)]
    return {"old": old, "rules": frozen}, histories, series, log.rows


def conduct(stage):
    import measure

    frozen, plans, episodes, journal = {}, [], [], []
    for device in machines.DEVICES[:2 if stage == "dev" else 3]:
        corpus, p, e, chain = collect(stage, device)
        frozen[device] = corpus
        plans.extend((device, *s) for s in p)
        episodes.extend((device, *s) for s in e)
        journal.extend((device, *s) for s in chain)
    files = {
        f"{stage}_training.json": notes(frozen),
        f"{stage}_marks.csv": sheet("device slot word profile mode target j "
                                     "rank latest row partial joint backfill", plans),
        f"{stage}_runs.csv": sheet("device run slot mode target j perm outcomes feedback", episodes),
        f"{stage}_log.csv": sheet("device round phase bytes digest", journal),
    }
    files.update(measure.reports(stage, frozen, plans, episodes))
    return files
