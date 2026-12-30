"""Local input replay and inspection of individual entries in the held ledger.

Run without arguments to check the original peak decisions, or pass an upstream
index and a job index to inspect a single decision and its separate audit.
"""

from itertools import islice
import json
import os
from pathlib import Path
import subprocess
import sys

from receipt_check import check, generate, lines


DRIVER = """
import json
import sys
sys.path.insert(0, '.')
from peak import Peak
for line in sys.stdin:
    width, delay, ordinary, calls = json.loads(line)
    press = Peak(width, delay, ordinary)
    output = []
    for notes, positions in calls:
        for pins, waited, stocked, duration in notes:
            press.receive(tuple(pins), waited, stocked, duration)
        output.append(press.choose(tuple(positions)))
    print(json.dumps(output))
"""


def gauges(width, word):
    return [1 if d == "1" else -1 for d in format(word, "0"+str(width)+"b")[::-1]]


def stream(key, rows):
    m, w = key[0], key[5]
    events = sorted((64*j+r[6], j) for j, r in enumerate(rows))
    pointer = 0
    messages = []
    for i, row in enumerate(rows):
        updates = []
        while pointer < len(events) and events[pointer][0] <= 64*i:
            j = events[pointer][1]
            x, _, t, b, finish, _, _ = rows[j]
            updates.append([gauges(m, x), t, b, finish-t])
            pointer += 1
        messages.append([updates, gauges(m, row[0])])
    return [m, w, key[7]+key[8], messages]


def send(packages):
    """The child gets local calls only. This is a sufficiency check, not a sandbox."""
    body = "".join(json.dumps(p, separators=(",", ":")) + "\n" for p in packages)
    proc = subprocess.run([sys.executable, "-IBS", "-c", DRIVER],
                          cwd=Path(__file__).resolve().parent, input=body, text=True,
                          check=True, capture_output=True)
    check(not proc.stderr, "worker diagnostics")
    return [json.loads(line) for line in proc.stdout.splitlines()]


def replay():
    counts = {}
    for label, base, policy in (("dev", "initial", "contest"), ("held", "held", "held")):
        packets, expected = [], []
        for index, (raw, actions) in enumerate(zip(lines(base+"_base"), lines(policy+"_peak"),
                                                   strict=True)):
            check(actions["index"] == index, "local packet index")
            key = tuple(raw["rig"])
            real = generate(key, actions["events"]["actual"])
            packets.append(stream(key, real))
            expected.append([r[2] for r in real])
        # Send the upstreams in reverse order. The drive resets for each one.
        results = send(reversed(packets))
        check(results[::-1] == expected, "local response mismatch")
        counts[label] = dict(tapes=len(expected), decisions=sum(map(len, expected)),
                             waits=sum(sum(v > 0 for v in y) for y in results))
    return counts


def take(label, index):
    return next(islice(lines(label), index, index+1))


def inspect(index, job):
    if not 0 <= index < 1440 or not 0 <= job < 65:
        raise ValueError("held upstream or job outside the ledger")
    raw = take("held_base", index)
    key = tuple(raw["rig"])
    ledger = take("held_peak", index)
    evidence = take("witnesses", index)
    branches = take("held_forks", index)
    old = raw["rows"]
    real = generate(key, ledger["events"]["actual"])
    packet = stream(key, real)
    packet[3] = packet[3][:job+1]
    decisions, = send([packet])
    check(decisions == [r[2] for r in real[:job+1]], "prefix mismatch")
    proof = next((entry for entry in evidence["proofs"] if entry[0] == job), None)
    verdict, = [name for name, mask in branches["votes"].items() if mask & (1 << job)]
    shown = []
    if proof:
        for source in proof[2]:
            code, _, t, b, end, _, known = real[source]
            check(64*source+known <= 64*job, "unsupported source")
            shown.append(dict(job=source, gauges=gauges(key[0], code), wait=t, stocked=b,
                              duration_after_submission=end-t, impulse=2*b-t))
    def charge(row, q):
        # Plate, clamp, cart, and clamp through cart. Positive difference means saved.
        trip = q+3*int(row[5]+q == row[4])
        return [row[4], 8+row[5], trip, 8+row[5]+trip]
    def net(q):
        return [a-b for a, b in zip(charge(old[job], q), charge(real[job], q))]
    return dict(upstream=index, job=job,
                local=dict(gauges=packet[3][-1][1], returned=sum(len(n) for n, _ in packet[3]),
                           verdict=verdict, chosen_wait=decisions[-1]),
                audit=dict(support=shown, leaders=proof[-1] if proof else None,
                           old_wait=old[job][2], target=bool(ledger["events"]["target"] & (1 << job)),
                           whole_schedule_pass_routes=ledger["primary_routes"],
                           saved_press_clamp_cart_chain={str(q): net(q) for q in range(12, 20)}))


if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent)
    if len(sys.argv) not in (1, 3):
        raise SystemExit("python3.14 -B review.py [upstream job]")
    report = replay() if len(sys.argv) == 1 else inspect(*map(int, sys.argv[1:]))
    print(json.dumps(report, indent=2, sort_keys=True))
