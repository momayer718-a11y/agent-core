"""Public one-shot equivalent of the development desk. Uses a disposable ledger."""

import json
import sys
from tempfile import TemporaryDirectory

from agent_core import Store

from .desk import consult
from .live import library, seed


def main():
    if len(sys.argv) != 3:
        raise SystemExit(
            "usage: python3 -B -m inheritance.relay.consult red '[1,2,3,4]'"
        )
    values = json.loads(sys.argv[2])
    if type(values) is not list or len(values) != 4:
        raise ValueError("four integer prices required")
    with TemporaryDirectory() as folder:
        lib = library(Store(folder))
        root = seed(lib)["schedule"]
        out = consult(lib, root, dict(zip("ABCD", values, strict=True)), sys.argv[1])
        print(json.dumps(out["answer"], sort_keys=True))


if __name__ == "__main__":
    main()
