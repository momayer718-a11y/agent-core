"""Read-only, offline reproduction of all central data, without a Git checkout."""
from pathlib import Path
import hashlib
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def snapshot():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.iterdir() if p.is_file()}


def main():
    if sys.argv[1:] or not __debug__:
        raise SystemExit("Run with Python 3.14, -B, without optimizations or arguments.")
    initial = snapshot()
    for step in ("world","gate","replay","drum","audit","chain","proof","ring","proofread","trace"):
        print("Checking",step,flush=True)
        subprocess.run([sys.executable,"-B",step+".py"],cwd=HERE,check=True)
        if snapshot()!=initial:
            raise RuntimeError("unexpected change while checking "+step)
    print("All central records matched. No file changed.")


if __name__=="__main__":
    main()
