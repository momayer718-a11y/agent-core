import contextlib
import copy
import io
import json
import tempfile
import unittest
from itertools import product
from pathlib import Path

from corework.cli import main
from corework.localscope import _check
from corework.precedent import explain, review
from corework.precedentbook import extend_book, inspect_book, open_book
from corework.precedentdemo import example


def local(target, rows, flags):
    cols = [f"t{i}" for i in range(len(target))]
    examples = [{"id": "r" + str(i), "values": list(v)} for i, v in enumerate(rows)]
    return _check(
        cols,
        {"values": list(target), "missing": []},
        examples,
        {r["id"]: f for r, f in zip(examples, flags, strict=True)},
    )


class Local(unittest.TestCase):
    def test_conflicting_elsewhere(self):
        s = local([1, 1], [[0, 0], [0, 0], [1, 0]], [True, False, True])
        self.assertEqual(s["state"], "consistent")
        self.assertEqual(
            s["gain"], [{"columns": ["t0"], "matches": ["r2"], "necessary": {"t0": "r1"}}]
        )
        self.assertEqual(s["other"], [])
        self.assertEqual(s["mode"], "local")

    def test_conflict_here(self):
        s = local([0, 0], [[0, 0], [0, 0], [1, 0]], [True, False, True])
        self.assertEqual(s["state"], "conflict")
        self.assertEqual(s["clash"], ["r0", "r1"])
        self.assertFalse(s["gain"] or s["other"])

    def test_record_does_not_erase_other(self):
        s = local([1, 1], [(0, 0), (0, 0), (1, 0), (0, 1)], [True, False, True, False])
        self.assertEqual(s["state"], "ambiguous")
        self.assertEqual([d["columns"] for d in s["gain"]], [["t0"]])
        self.assertEqual([d["columns"] for d in s["other"]], [["t1"]])

    def test_one_sided(self):
        self.assertEqual(local([None], [], [])["state"], "unseen")
        self.assertEqual(local([0], [(None,)], [True])["state"], "unseen")
        s = local([None], [(None,)], [False])
        self.assertEqual(s["mode"], "exact")
        self.assertIsNone(s["other"][0]["necessary"])
        self.assertEqual(s["state"], "opposed")

    def test_asymmetry_in_minimum_lengths(self):
        q = local([0, 0, 0], [[0, 0, 0], [1, 1, 0], [1, 0, 1]], [True, False, False])
        self.assertEqual([r["columns"] for r in q["gain"]], [["t0"], ["t1", "t2"]])
        self.assertEqual(q["gain"][1]["necessary"], {"t1": "r1", "t2": "r2"})

    def test_no_vacuous_matches(self):
        # A mask separating every negative row can have no positive support.
        s = local([1, 1], [(0, 0), (0, 0)], [True, False])
        self.assertEqual((s["state"], s["gain"], s["other"]), ("unseen", [], []))

    def test_label_swap_and_permutation(self):
        values = list(product([0, 1, None], repeat=3))
        flags = [i % 3 == 1 for i in range(len(values))]
        for x in values:
            a = local(x, values, flags)
            b = local(x, values, [not k for k in flags])
            self.assertEqual(a["gain"], b["other"])
            self.assertEqual(a["other"], b["gain"])
            c = local(x, values[::-1], flags[::-1])
            self.assertEqual(a["state"], c["state"])

    def test_width(self):
        x = [1] * 12
        a = local(
            x,
            [x] + [[int(i != j) for i in range(12)] for j in range(12)],
            [True] + [False] * 12,
        )
        self.assertEqual(len(a["gain"]), 1)
        self.assertEqual(len(a["gain"][0]["necessary"]), 12)

    def test_consistency_across_cuts(self):
        c = example()
        a, b = [review(c, i, focus="I", local_scope=True)["rows"][0] for i in (130, 131)]
        self.assertEqual(a["at_decision"], b["at_decision"])
        self.assertEqual(a["prior"]["local_scope"]["state"], "ambiguous")
        self.assertEqual(b["prior"]["local_scope"]["state"], "consistent")
        self.assertEqual(b["outcome"]["label"], "harm")
        self.assertIn("删 stock 会混入 F", explain(review(c, 131, focus="I", local_scope=True)))
        for item in c["events"]:
            if item["kind"] == "cue" and item["column"] == "stock" and item["id"] == "I":
                c["events"].remove(item)
                break
        self.assertEqual(
            review(c, 131, focus="I", local_scope=True)["rows"][0]["prior"]["local_scope"][
                "state"
            ],
            "missing",
        )

    def test_old_fields_unchanged(self):
        sample = example()
        for key in "FGHIJK":
            one = review(sample, 131, focus=key, local_scope=True)
            two = review(sample, 131, focus=key)
            for section in ("prior", "at_decision"):
                one["rows"][0][section].pop("local_scope")
            self.assertEqual(one, two)
        with self.assertRaises(ValueError):
            review(sample, 131, local_scope=True)
        with self.assertRaises(ValueError):
            review(sample, 131, focus="I", local_scope=1)

    def test_check_does_not_mutate_input(self):
        c = example()
        clone = copy.deepcopy(c)
        a = review(c, 131, focus="I", local_scope=True)
        a["rows"][0]["prior"]["local_scope"]["gain"][0]["columns"].clear()
        self.assertEqual(c, clone)

    def test_book_cli_and_scope(self):
        c = example()
        with tempfile.TemporaryDirectory() as root:
            data = Path(root) / "input"
            book = Path(root) / "book"
            data.write_text(json.dumps(c))
            p = open_book(book, c["plan"])["checkpoint"]
            with self.assertRaises(ValueError):
                inspect_book(book, local_scope=True)
            h = extend_book(book, p, c["events"], 131)["checkpoint"]
            v = inspect_book(book, check=h, focus="I", local_scope=True)
            self.assertEqual(v["view"], review(c, 131, focus="I", local_scope=True))
            args = ["--focus", "I", "--local-scope"]
            for path in [
                ["precedent", str(data), "--before", "131"],
                ["audit-precedent", str(book), "--check", h],
            ]:
                o = io.StringIO()
                with contextlib.redirect_stdout(o):
                    self.assertEqual(main(path + args), 0)
                self.assertEqual(
                    json.loads(o.getvalue()), v if path[0].startswith("audit") else v["view"]
                )
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(main(path + ["--local-scope"]), 2)

    def test_actual_local_certificates_in_cli(self):
        c = example()
        for e in c["events"]:
            if e["id"] != "F":
                continue
            if e["kind"] == "cue" and e["column"] == "lane":
                e["value"] = 1
            if e["kind"] == "cue" and e["column"] == "stock":
                e["value"] = 1
            if e["kind"] == "pair":
                for tables in e["conditions"].values():
                    for k in ["lane", "stock"]:
                        tables[k]["a"][0] = 1
        v = review(c, 131, focus="I", local_scope=True)
        row = v["rows"][0]["prior"]
        self.assertEqual(
            (row["state"], row["local_scope"]["state"]), ("conflict", "consistent")
        )
        self.assertIn("相同条件得失相反", explain(v))
        self.assertEqual(row["local_scope"]["gain"][0]["columns"], ["lane"])
