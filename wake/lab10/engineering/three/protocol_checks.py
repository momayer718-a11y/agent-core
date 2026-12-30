"""Fault cases for the research exchange and its full-feedback scoring."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from files import table
import holdout
import scoring


def exchange(commands, extra=False):
    scripts = ["cadence.py", "observer.py"] + (["extension.py"] if extra else [])
    model = holdout.model() if extra else Path("frozen.json").read_bytes()
    transcript = json.dumps(json.loads(model)) + "\n" + "\n".join(commands) + "\n"
    with TemporaryDirectory() as here:
        for script in scripts:
            (Path(here) / script).write_bytes(Path(script).read_bytes())
        return subprocess.run([sys.executable, "-B", "-E", "-S", scripts[-1]], cwd=here,
                              input=transcript, text=True, encoding="ascii", capture_output=True)


class ProtocolTests(unittest.TestCase):
    def test_both_staged_exchanges(self):
        for extra in (False, True):
            r = exchange(["N1", "P", "QA", "Rr00" if extra else "Rr0"], extra)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.splitlines(), ["ok", "070000" + "000" * extra, "r0", "ok"])

    def test_bad_order_and_incomplete_tick(self):
        for body in (["QA"], ["Rr0"], ["P", "Rr0"], ["P", "P"], ["P", "N1"],
                     ["P", "QA", "Rr"], ["P", "QA", "QB"], ["P"], ["P", "QA"]):
            with self.subTest(body=body):
                r = exchange(["N1", *body])
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("ValueError", r.stderr)
        self.assertNotEqual(exchange(["N1", "P", "QA", "Rr0"], True).returncode, 0)

    def test_one_world_does_not_change_another(self):
        a = exchange(["N2", "P", "QAB", "Rr00g00", "P", "QAA", "Rr00r00"], True)
        b = exchange(["N2", "P", "QAC", "Rr00r00", "P", "QCB", "Rb00g00"], True)
        self.assertEqual((a.returncode, b.returncode), (0, 0))
        left, right = a.stdout.splitlines(), b.stdout.splitlines()
        self.assertEqual(left[1], right[1])
        self.assertEqual(left[4][:9], right[4][:9])
        self.assertNotEqual(left[4][9:], right[4][9:])
        self.assertNotEqual(left[5][:2], right[5][:2])

    def test_incomplete_evidence_aborts_ranking(self):
        for old, visible in (("?", "g"), ("r", "?"), ("?", "?")):
            files = {"trial_pre.csv": table([dict(case=0)]),
                     "trial_at.csv": table([dict(case=0, requests="A", old=old)]),
                     "trial_seen.csv": table([dict(case=0, visible=visible)])}
            with self.assertRaisesRegex(ValueError, "incomplete feedback"):
                scoring.evaluate(files, "trial")


if __name__ == "__main__":
    unittest.main()
