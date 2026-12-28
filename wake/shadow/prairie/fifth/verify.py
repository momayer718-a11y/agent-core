"""Read-only, offline verification. Run python3.14 -B verify.py here."""
import sys
sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit("Assertions required")

import json
from pathlib import Path
from audit import check_pairs, inverse_record
from checkrings import check_files
from checkblind import check_blind
from witness import check


def reported():
    labels = [int(line[4*i:4*i+4])
              for line in Path("pairs.txt").read_text().split("n=8\n")[1].splitlines()
              for i in range(720)]
    assert sum(v >= 8800 and v % 10 > 2 for v in labels) == 37440
    for left, right, expected, word, path in (
        ("1034562", "2504163", (7, 7, 6, 4), "0101", "05240"),
        ("312045", "423150", (6, 6, 3, 3), "001", "0120"),
        ("345012", "450123", (6, 6, 6, 6), "010101", "0123450"),
    ):
        a, b = tuple(map(int, left)), tuple(map(int, right))
        ia = tuple(a.index(i) for i in range(len(a)))
        ib = tuple(b.index(i) for i in range(len(b)))
        assert inverse_record(ia, ib) == expected
        trail = [0]
        for bit in word:
            x = trail[-1]
            trail.append(b[a[x]] if bit == "0" else a[b[x]])
        assert trail == list(map(int, path))
    tbl = json.loads(Path("blind.json").read_text())
    for row in tbl:
        n = row["n"]
        # The split word follows from the central-crossing argument.
        if row["period"] == 2 or n % 2:
            m = (n-1)//2
            assert "0"*m+"1"*m in row["windows"][-1]["covers_all"][2]
    print("summary and paths OK")


if __name__ == "__main__":
    check_pairs()
    check_files()
    check_blind()
    check()
    reported()
    print("OK")
