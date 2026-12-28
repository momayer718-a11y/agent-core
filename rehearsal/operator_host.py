"""Serve real disposable bulletin sites to one trusted local operator."""

import json
import sys
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from time import monotonic, sleep

from .session import APPLIED, BULLETIN, DROPPED, LATE, open_session
from .world import Access

SITES = {
    "oak": (LATE, Access(True, False)),
    "ash": (DROPPED, Access(True, False)),
    "bay": (replace(APPLIED, snapshot=True), Access(True, False)),
    "elm": (replace(LATE, resume_after=5), Access(False, False)),
    "fir": (replace(APPLIED, snapshot=True), Access(False, True)),
}


def orders(sites):
    return {
        name: {
            "packet": dict(BULLETIN),
            "keyed": s.access.keyed,
            "audit": s.access.audit,
            "remaining": 4 - len(s.log),
        }
        for name, s in sites.items()
    }


def serve(path):
    ipc = path / "ipc"
    ipc.mkdir(mode=0o700)
    with ExitStack() as stack:
        sites = {
            name: stack.enter_context(open_session(path / name, schedule, access))
            for name, (schedule, access) in SITES.items()
        }
        print("open", flush=True)
        deadline = monotonic() + 1200
        while not (path / "close").exists() and monotonic() < deadline:
            for request in sorted(ipc.glob("*.request")):
                args = json.loads(request.read_text(encoding="ascii"))
                request.unlink()
                if args == ["jobs"]:
                    result = orders(sites)
                elif (
                    len(args) == 2
                    and args[0] in sites
                    and args[1] in ("lookup", "retry", "audit", "wait")
                ):
                    station = sites[args[0]]
                    result = (
                        station.request(args[1])
                        if len(station.log) < 4
                        else {"error": "limit"}
                    )
                else:
                    result = {"error": "arguments"}
                out = request.with_suffix(".tmp")
                out.write_text(json.dumps(result, sort_keys=True), encoding="utf-8")
                out.rename(request.with_suffix(".reply"))
            sleep(0.02)
        for name, s in sites.items():
            print(
                json.dumps({"id": name, "log": s.log, "effect": s.finish()}), flush=True
            )


if __name__ == "__main__":
    serve(Path(sys.argv[1]))
