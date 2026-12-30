"""Build a deterministic single-file trial from a trusted checkout, without downloads."""

import io
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

# Do not sweep untracked scripts, local data or unrelated research into the carrier.
SOURCES = {
    "agentroom": "__init__ __main__ cli clients demo engine example projection stdio storage",
    "corework": (
        "__init__ authority blocks continuity contract effects events evidence files "
        "frontier impact journal projection ranges reconcile renewal witness workspace"
    ),
}


def build():
    root = Path(__file__).resolve().parent.parent
    buffer = io.BytesIO()

    def put(p, b):
        info = ZipInfo(str(p))
        info.external_attr = 0o100644 << 16
        z.writestr(info, b, compress_type=ZIP_DEFLATED)

    with ZipFile(buffer, "w") as z:
        put("__main__.py", b"from agentroom.cli import main\nraise SystemExit(main())\n")
        put("LICENSE", (root / "LICENSE").read_bytes())
        for name, files in SOURCES.items():
            for module in files.split():
                p = root / name / (module + ".py")
                if p.is_symlink():
                    raise ValueError("unexpected link")
                put(p.relative_to(root).as_posix(), p.read_bytes())
    return buffer.getvalue()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("python3 -m agentroom.pack FILE.pyz")
    raw = build()
    with Path(sys.argv[1]).open("xb") as target:
        target.write(raw)
    print("agent-room", len(raw), "bytes")
