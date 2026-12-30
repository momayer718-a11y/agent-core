"""Recreate development totals or the full decision records on stdout."""

import json
import sys

from trial import run, encode
from worlds import workshop, undirected


def measure():
    bench, a = run([workshop()])
    roads, b = run(undirected())
    return dict(workshop=bench, undirected=roads), a + b


if __name__ == "__main__":
    totals, receipts = measure()
    if sys.argv[1:] == ["--records"]:
        for record in receipts:
            sys.stdout.buffer.write(encode(record))
    elif not sys.argv[1:]:
        print(json.dumps(totals, indent=2, sort_keys=True))
    else:
        raise SystemExit("unexpected argument")
