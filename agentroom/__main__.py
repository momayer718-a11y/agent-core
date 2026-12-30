"""Run from a checkout, the module launcher, or an isolated zipapp."""

if not __package__:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agentroom.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
