"""Try the same public development surface with a fresh, disposable catalog."""

import sys
from tempfile import TemporaryDirectory

from .lab.entry import entry
from .trace import rooms


def main():
    if len(sys.argv) < 2:
        raise SystemExit("Choose a room: sand, river, larch, fern, atlas or fog")
    name = sys.argv.pop(1)
    with rooms() as hosts, TemporaryDirectory() as directory:
        if name not in hosts:
            raise SystemExit("unknown room")
        entry(directory, hosts[name])


if __name__ == "__main__":
    main()
