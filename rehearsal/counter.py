"""A text counter for one local operator. Private file IPC, no external service."""

import json
import sys
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

HELP = """./desk jobs
./desk STATION lookup|retry|audit|wait

jobs gives the target request, available features and remaining calls per station.
lookup reads the slot from this desk's current view. It can be behind the writer.
retry resubmits exactly the original message. A receipt identifies a committed post.
keyed=true guarantees that the same request cannot add another entry.
audit is available only if advertised. It inspects current rows under an exclusive
gate or reports busy while a writer is still working. No unrelated writers.
wait yields one turn to the service. The action limit includes failed calls.
Each station already contains an earlier issue. No delete or update.
"""


def send(directory, args):
    if args in ([], ["-h"], ["--help"], ["help"]):
        print(HELP)
        return
    key = uuid4().hex
    pending = directory / (key + ".tmp")
    pending.write_text(json.dumps(args), encoding="ascii")
    pending.rename(directory / (key + ".request"))
    reply = directory / (key + ".reply")
    deadline = monotonic() + 30
    while not reply.exists():
        if monotonic() > deadline:
            raise TimeoutError("operator expired")
        sleep(0.01)
    print(reply.read_text(encoding="utf-8"))
    reply.unlink()


if __name__ == "__main__":
    send(Path(sys.argv[1]), sys.argv[2:])
