"""Small fixtures, malformed archives and transfer checks using development rows."""

from pathlib import Path
import unittest

from forecast import predict
from press import archive, run, table, words
from train import compile_archive, frozen


def damaged(rows):
    """Flip only the last output of the first block, retaining one row per job."""
    key = "0011,yyyyyyyy,"
    for row in rows.splitlines():
        if row.startswith(key):
            return rows.replace(row + "\n", key + str(1 - int(row[-1])) + "\n")
    raise ValueError("damaged control not found")


class PressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = archive()
        cls.rules, cls.log = compile_archive(cls.text)

    def test_development_rebuild(self):
        base = Path(__file__).resolve().parent
        for name, data in (("archive.csv", self.text), ("attempts.csv", table(self.log)),
                           ("rules.json", frozen(self.rules))):
            self.assertEqual((base / name).read_bytes(), data.encode())

    def test_unordered_archive(self):
        head, *records = self.text.splitlines()
        text = "\n".join([head, *reversed(records)]) + "\n"
        self.assertEqual(compile_archive(text), (self.rules, self.log))

    def test_no_last_write_wins(self):
        for extra in ("0011,,0", "0011,,1"):
            with self.assertRaises(ValueError):
                compile_archive(self.text + extra + "\n")
        with self.assertRaises(ValueError):
            compile_archive(self.text.replace("0011,,0\n", ""))

    def test_damaged_observation(self):
        rules, _ = compile_archive(damaged(self.text))
        self.assertIsNone(rules["0011"])
        with self.assertRaises(ValueError):
            predict(rules, ["0011"], ["x"])

    def test_valid_inputs_only(self):
        for layout, word in (("0", "xx"), ("abcd", ""), ("0011", "X")):
            with self.assertRaises(ValueError):
                predict(self.rules, [layout], [word])
        with self.assertRaises(ValueError):
            predict({**self.rules, "0011": dict(start=0, nodes=[[0, -1, 0]])}, ["0011"], [""])

    def test_simple_mechanics(self):
        self.assertEqual(run("0011", ""), ("0", 0, True))
        self.assertEqual(run("0011", "y"), ("0", 1, False))
        self.assertEqual(run("0011", "y", skip_equal=True), ("0", 0, True))
        self.assertEqual(run("0011", "xy"), ("1", 2, False))
        self.assertEqual(run("0011", "xy", renamed=True), ("0", 0, False))

    def test_training_job_transfer(self):
        cases = list(words(0, 8))
        layouts = list(self.rules)
        guessed = predict(self.rules, layouts, cases)
        for word, predictions in zip(cases, guessed, strict=True):
            self.assertEqual(predictions["paired"]["prints"],
                             "".join(run(layout, word)[0] for layout in layouts))
            self.assertEqual(predictions["single"], predictions["complement"])

    def test_ties_and_record_order(self):
        cases = predict(self.rules, ["0101", "0011"], ["", "xy", "yx"])
        self.assertEqual(cases[0]["single"]["prints"], "?0")
        self.assertEqual(cases[1]["paired"]["sources"], [2])
        self.assertEqual(cases[2]["paired"]["sources"], [0])
        self.assertEqual(cases[1]["sorted"], cases[2]["sorted"])


if __name__ == "__main__":
    unittest.main()
