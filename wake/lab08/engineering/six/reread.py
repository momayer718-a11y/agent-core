"""Post hoc checks over frozen ledgers only. No world simulation."""

from collections import defaultdict
from statistics import median

from board_reader import Receiver
from review import check, events, read_table, write


def vote(stream, e, treatment, opposite):
    # Each record is (arrival relative to first, wait, queue, posting delay).
    gaps = [right[0] - left[0] for left, right in zip(stream, stream[1:])]
    actor = Receiver("loose")
    for j in range(e + 1):
        t, actual, q, lag = stream[j]
        w = actor.choose(None if not j else gaps[j - 1])
        check(actual == w, "changed prior vote")
        if j == e and treatment == "exchange":
            lag = opposite[e][3]
        elapsed = None if j == e and treatment == "mask" else 1 + q + lag
        actor.receive(w, q + 1, elapsed)
    current = median(gaps[e - 5:e]) if treatment == "normal" else gaps[e]
    return actor.choose(current)


def examine(data, tag):
    sites = read_table(data, tag, "cases")
    dates, paths = events(data, tag)
    records = {(int(r["id"]), int(r["arm"]), r["rule"]): int(r["trace"])
               for r in read_table(data, tag, "runs") if r["rule"] in ("keep", "loose")}
    terms = ("period", "first", "old", "advance", "other", "cycle", "phase", "event", "tail")
    meta = {int(r["id"]): r for r in sites if r["arm"] == "0"}
    plain = {tuple(r[k] for k in terms): i for i, r in meta.items()}
    streams = {}
    for c in sites:
        i, arm = int(c["id"]), int(c["arm"])
        s = 1 - int(c["first"])
        time = dates[int(c["calendar"])]
        for policy in ("keep", "loose"):
            k = i, arm, policy
            channels = paths[records[k]]
            streams[k] = tuple((t[s] - time[0][s], *w[s*3:s*3+3])
                               for t, w in zip(time, channels, strict=True))
    edits = []
    unused = defaultdict(lambda: [[], []])
    linked = []
    for i, c in meta.items():
        left, right = (streams[i, arm, "keep"] for arm in (0, 1))
        if left == right:
            linked.append((i, i, 1))
        else:
            unused[left][0].append(i)
            unused[right][1].append(i)
        if c["old"] != "0":
            continue
        e = int(c["event"])
        zero = plain[tuple("0" if k == "advance" else c[k] for k in terms)]
        for arm in (0, 1):
            log = streams[i, arm, "loose"]
            peer = streams[i, 1 - arm, "loose"]
            check(log[:e + 1] == streams[i, arm, "keep"][:e + 1], "different history")
            answers = [vote(log, e, mode, peer) for mode in ("read", "mask", "exchange", "normal")]
            check(answers[0] == log[e + 1][1], "observed decision")
            edits.append((i, arm, c["advance"], c["other"], log[e][2] + 1, log[e][3],
                          peer[e][3], *answers, zero, streams[zero, arm, "loose"][e + 1][1]))
    for a, b in unused.values():
        linked.extend((l, r, 0) for l, r in zip(sorted(a), sorted(b)))
    check(len({l for l, _, _ in linked}) == len({r for _, r, _ in linked}) == len(linked),
          "reused scene")
    opposite = []
    for l, r, same in linked:
        check(streams[l, 0, "keep"] == streams[r, 1, "keep"], "different records")
        opposite.append((l, r, same, *(meta[z][k] for z in (l, r)
                                      for k in ("period", "first", "old", "advance", "other",
                                                "cycle", "phase"))))
    lower = next(r for r in read_table(data, tag, "bounds") if r["view"] == "all")
    check(int(lower["unavoidable"]) == len(opposite), "incomplete matching")
    return {tag + "_edits.csv": write(("id arm advance other elapsed lag peer_lag "
                                       "read mask exchange normal without_id without_wait"), edits),
            tag + "_conflicts.csv": write(("aligned moved direct period0 first0 old0 advance0 "
                                           "other0 cycle0 phase0 period1 first1 old1 advance1 "
                                           "other1 cycle1 phase1"), opposite)}
