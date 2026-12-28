"""Localize cold-start opens, without opening the synthetic database."""
from pathlib import Path
import sys
import sysconfig
import run

if __name__ == "__main__":
    library = Path(sysconfig.get_path("stdlib")).resolve()
    events = []

    def inspect(event, args):
        if event == "open":
            name, mode, _ = args
            path = Path(name).resolve()
            events.append((path.is_relative_to(library) and "site-packages" not in path.parts,
                           path.suffix, mode))

    sys.addaudithook(inspect)
    for phase in ("cold", "warm"):
        events.clear()
        Path("agent-core.sqlite").absolute().as_uri()
        print(phase, len(events), sorted(set(events)))
