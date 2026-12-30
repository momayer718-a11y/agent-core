"""Negative tests on real, isolated research processes."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


def exchange(commands, reader="watch", header=None):
    if header is None:
        header = json.dumps(json.loads(Path("frozen.json").read_bytes())["slide"])
    modules = ["watch.py", "revision.py"] if reader == "revision" else [reader + ".py"]
    with TemporaryDirectory() as folder:
        for name in modules:
            (Path(folder) / name).write_bytes(Path(name).read_bytes())
        return subprocess.run([sys.executable, "-B", "-E", "-S", modules[-1]], cwd=folder,
                              input="\n".join([header, *commands, ""]), text=True, encoding="ascii",
                              capture_output=True, timeout=20)


def staged(packets, n=1):
    rows = ["N" + str(n)]
    for q, feedback in packets:
        rows.extend(("P", "Q" + q, "R" + feedback))
    return rows


class Exchanges(unittest.TestCase):
    def pre(self, packets, reader="watch", header=None, n=1):
        proc = exchange(staged(packets, n), reader, header)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc.stdout.splitlines()[1::3]

    def test_missing_is_not_an_observed_zero(self):
        missing = [("1", "1000"), ("0", "0---"), ("0", "0200")]
        closed = missing.copy()
        closed[1] = ("0", "0100")
        self.assertEqual(self.pre(missing), ["...", "...", "..."])
        self.assertEqual(self.pre(closed), ["...", "...", "!.."])

    def test_only_after_arrival(self):
        transcript = [("1", "1000"), ("0", "0---"), ("0", "0110"), ("0", "0300")]
        self.assertEqual(self.pre(transcript), ["...", "...", "...", "aaa"])

    def test_unrelated_clamp_excludes_the_right_line_under_equality(self):
        inputs = [("1", "1000"), ("0", "0121"), ("0", "0200")]
        self.assertEqual(self.pre(inputs, "revision"), [".....", ".....", "b.a.b"])

    def test_partial_cart_cannot_be_read(self):
        lines = [("1", "1--"), ("1", "0--"), ("0", "167"), ("0", "0--")]
        self.assertEqual(self.pre(lines, "reader", "middle 2"), [".", ".", ".", "a"])
        bad = exchange(staged([("1", "100")]), "reader", "middle 2")
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("early cart", bad.stderr)

    def test_bad_order_future_stamp_and_interruption(self):
        for body in (["Q0"], ["R0000"], ["P", "P"], ["P", "R0000"], ["P", "N1"],
                     ["P", "Q0", "Q0"], ["P"], ["P", "Q0"], ["P", "Q0", "R000"],
                     ["P", "Q0", "R0100"]):
            with self.subTest(body=body):
                proc = exchange(["N1", *body])
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn("ValueError", proc.stderr)

    def test_two_neighbors_do_not_share_evidence(self):
        lines = [("11", "10001000"), ("00", "01100101"), ("00", "02000200")]
        self.assertEqual(self.pre(lines, n=2), ["......", "......", "aaabbb"])


if __name__ == "__main__":
    unittest.main()
