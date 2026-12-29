"""Compile in a temporary directory and collect short lines, without touching the archive."""
import subprocess, tempfile
from pathlib import Path
from collections import defaultdict
from tables import ROOT


def job(src):
    out = defaultdict(list)
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "local"
        subprocess.run(["c++", "-std=c++17", "-O3", "-Wall", "-Wextra",
                        str(ROOT / (src+".cpp")), "-o", str(exe)], check=True)
        data = subprocess.check_output([str(exe)], text=True, cwd=tmp)
        for line in data.splitlines():
            tag, *v = line.split()
            out[tag].append(v)
    return dict(out)
