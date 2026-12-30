"""Strip names and all actions. Replay one observation depth at a time."""

from collections import Counter, defaultdict
import csv
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys

from audit_site import csv_output, ensure


ROOT = Path(__file__).resolve().parent
BATCHES = ("dev", "hold", "short", "long", "cycle", "check")
LIVE = set("erase one three keep wrong double old flat rise fall lag confirm confirm3".split())


def key_for(batch, mode):
    if batch not in ("short", "long"):
        return mode
    if mode == "wrong":
        mode = "displaced"
    if mode in ("displaced", "flat", "rise", "fall"):
        return mode + (".4" if batch == "short" else ".7")
    return mode


def collect(data):
    inputs = defaultdict(Counter)
    jobs = 0
    total = 0
    for batch in BATCHES:
        def read(name):
            return csv.DictReader(StringIO(data[batch + "_" + name + ".csv"]))

        cases = list(read("cases"))
        if batch in ("short", "long"):
            dates = [c["arrivals"] for c in cases]
        else:
            slots = [r["arrivalA_arrivalB"] for r in read("arrivals")]
            dates = [slots[int(c["calendar"])] for c in cases]
        trace = [r["outsideA_queueA_outsideB_queueB"] for r in read("traces")]
        for r in read("runs"):
            total += 1
            clock = dates[int(r["id"])]
            jobs += 2 * (1 + clock.count("/"))
            if r["policy"] in LIVE:
                key = key_for(batch, r["policy"])
                inputs[key][clock, trace[int(r["trace"])]] += 1
    ensure((total, jobs) == (60828, 3096648), "complete runs")
    return inputs


def levels(work):
    # Intern the observable prefix only. Every previous submission is hidden
    # from the new reader. Its own prior action will be available in its state.
    rows = []
    for (clock, log), times in work.items():
        for side in range(2):
            key = -1
            done = -1
            for i, (ab, step) in enumerate(zip(clock.split("/"), log.split("/"), strict=True)):
                if i == len(rows):
                    rows.append({})
                now = int(ab.split(".")[side])
                delay = int(step[side * 2])
                signature = key, done, now
                record = rows[i].setdefault(signature, [len(rows[i]), delay, 0, 0])
                ensure(record[1] == delay, "one visible past led to different decisions")
                record[2] += times
                record[3] |= 1 << side
                key = record[0]
                done = now + delay + int(step[side * 2 + 1]) + 1
    return rows


def blind(data):
    records = []
    cmd = [sys.executable, "-I", "-S", "-B", str(ROOT / "local_reader.py")]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as reader:
        def send(value):
            reader.stdin.write(json.dumps(value, separators=(",", ":")) + "\n")
            reader.stdin.flush()
        try:
            for rule, work in sorted(collect(data).items()):
                send(rule)
                n = different = both = waited = 0
                for step in levels(work):
                    send(list(step))
                    result = reader.stdout.readline().strip()
                    expected = "".join(str(case[1]) for case in step.values())
                    ensure(result == expected, ("local replay disagreed", rule))
                    for _, act, multiplicity, mask in step.values():
                        different += 1
                        n += multiplicity
                        both += int(mask == 3)
                        waited += act * multiplicity
                send([])
                records.append([rule, sum(work.values()), n, different, both, waited])
            send("")
            reader.stdin.close()
            ensure(reader.stdout.read() == "closed\n" and reader.wait() == 0, "local reader exit")
        finally:
            if reader.poll() is None:
                reader.kill()
    return csv_output("rule runs decisions distinct_inputs seen_on_both waits".split(), records)
