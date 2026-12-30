"""Exchange one step at a time with an isolated observer. No test labels."""

from pathlib import Path
import json
import subprocess
import sys

from series import ORDERS, STATIONS, csv_table, meters, profiles, queue

HERE = Path(__file__).resolve().parent


def record(folder=HERE):
    past = json.loads((folder / "training.json").read_text())
    rules = json.loads((folder / "rules.json").read_text())
    keys = [(p, order) for p in profiles() for order in ORDERS]
    sealed = []
    with subprocess.Popen([sys.executable, "-B", "-I", "-S", "observer.py"], cwd=folder,
                          text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as actor:
        def ask(event):
            print(json.dumps(event, separators=(",", ":")), file=actor.stdin, flush=True)
            return json.loads(actor.stdout.readline())

        if ask({"past": past, "streams": len(keys)}) != rules:
            raise ValueError("frozen rules differ")
        for turn in range(4):
            before = ask("begin")
            readings = {p: meters(p, turn) for p in profiles()}
            queues = [queue(order, turn) for _, order in keys]
            live = [{} for _ in keys]
            for position in range(4):
                step = [(qs[position], readings[p][qs[position]])
                        for qs, (p, _) in zip(queues, keys, strict=True)]
                replies = ask(step)
                for row, (q, _), (proposal, flag) in zip(live, step, replies, strict=True):
                    if proposal != rules[q]["proposal"] or q in row:
                        raise ValueError("proposal changed or repeated station")
                    row[q] = flag
            for (p, order), scopes, current in zip(keys, before, live, strict=True):
                if len({s.count("1") for s in scopes}) != 1:
                    raise ValueError("unmatched hold counts")
                inline = "".join(current[q] for q in STATIONS)
                sealed.append((p, order, turn + 1, *scopes, inline))
        actor.stdin.close()
        if actor.wait() != 0:
            raise ValueError("observer failed")
    return csv_table("profile order round pre shift1 shift2 shift3 inline", sealed)


if __name__ == "__main__":
    sys.stdout.write(record())
