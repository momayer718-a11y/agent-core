"""Contract and boundary checks for front()."""

from copy import deepcopy
import itertools
import unittest

from waitfront import front


class L(list):
    pass


class D(dict):
    pass


class S(str):
    pass


class N(int):
    pass


TOP = (1 << 63) - 1


def row(name, *times):
    return {"id": name, "costs": list(times)}


class WaitFrontTests(unittest.TestCase):
    def test_empty_actions_still_validate_jobs(self):
        self.assertEqual(front(["j"], []), {"front": [], "pairs": []})
        with self.assertRaises(ValueError):
            front([], [])

    def test_one_action_and_shared_names(self):
        self.assertEqual(front(["X"], [row("X", 0)]), {"front": ["X"], "pairs": []})

    def test_ties_and_opposed_changes_in_original_order(self):
        self.assertEqual(front(["z", "b", "A", "2"],
                               [row("z", 3, 1, 2, 4), row("A", 1, 2, 2, 0),
                                row("b", 1, 2, 2, 0)]),
                         {"front": ["z", "A", "b"], "pairs": [
                             dict(base="z", trial="A", faster=["z", "2"], slower=["b"]),
                             dict(base="z", trial="b", faster=["z", "2"], slower=["b"]),
                             dict(base="A", trial="z", faster=["b"], slower=["z", "2"]),
                             dict(base="A", trial="b", faster=[], slower=[]),
                             dict(base="b", trial="z", faster=["b"], slower=["z", "2"]),
                             dict(base="b", trial="A", faster=[], slower=[])]})

    def test_no_pruning_of_dominated_pairs(self):
        out = front(["r", "q"], [row("t", 7, 5), row("d", 3, 5), row("e", 7, 5),
                                 row("m", 3, 4), row("s", 3, 4)])
        self.assertEqual(out["front"], ["m", "s"])
        self.assertEqual([(r["base"], r["trial"]) for r in out["pairs"]],
                         list(itertools.permutations("tdems", 2)))
        self.assertEqual(out["pairs"][1]["faster"], [])
        self.assertEqual(out["pairs"][2]["faster"], ["r", "q"])

    def test_single_small_loss_blocks_dominance(self):
        out = front(["a", "B"], [row("x", TOP, 0), row("y", 0, 1)])
        self.assertEqual(out["front"], ["x", "y"])
        self.assertEqual(out["pairs"][0]["slower"], ["B"])

    def test_accepted_endpoints_and_case(self):
        key = "0"+".-_"*21
        out = front([key, "x", "X"], [row("x", 0, TOP, TOP), row(key, 0, TOP, TOP-1)])
        self.assertEqual(out["front"], [key])
        self.assertEqual(out["pairs"][0]["faster"], ["X"])

    def test_permutations_preserve_the_set(self):
        rows = [row("d", 4, 2), row("x", 0, 4), row("m", 3, 2)]
        for indices in itertools.permutations(range(3)):
            perm = [rows[i] for i in indices]
            out = front(["j", "k"], perm)
            self.assertEqual(out["front"], [r["id"] for r in perm if r["id"] != "d"])

    def test_no_inputs_or_result_lists_aliased(self):
        times = [2, 3]
        jobs = ["a", "b"]
        actions = [dict(id="x", costs=times), dict(id="y", costs=times), row("z", 0, 4)]
        copy = deepcopy((jobs, actions))
        result = front(jobs, actions)
        result["front"].clear()
        result["pairs"][0]["faster"].append("other")
        result["pairs"][1]["slower"].clear()
        self.assertEqual(result["pairs"][2]["faster"], [])
        self.assertEqual(result["pairs"][3]["slower"], ["b"])
        self.assertEqual((jobs, actions), copy)
        self.assertEqual(front(jobs, actions)["front"], ["x", "y", "z"])

    def test_bad_containers(self):
        for value in (None, False, {}, 1, "x", ("x",), L(["x"])):
            with self.subTest(value=value), self.assertRaises(ValueError):
                front(value, [])
        for value in (None, {}, 0, (), "", L([row("x", 1)])):
            with self.subTest(value=value), self.assertRaises(ValueError):
                front(["w"], value)

    def test_duplicate_in_each_namespace(self):
        with self.assertRaises(ValueError):
            front(["x", "x"], [])
        entry = row("x", 3)
        for other in (entry, row("x", 0)):
            with self.assertRaises(ValueError):
                front(["x"], [entry, other])

    def test_invalid_ids(self):
        for bad in ("", ".", "_a", "-x", "x y", "x/y", "x\n", "é", "０", "x"*65,
                    [], {}, True, 1, None, S("x")):
            with self.subTest(job=bad), self.assertRaises(ValueError):
                front([bad], [])
            with self.subTest(action=bad), self.assertRaises(ValueError):
                front(["j"], [row(bad, 1)])

    def test_malformed_row_rejected_even_at_tail(self):
        for bad in ([], None, {}, 1, {"id": "m"}, {"costs": [0]}, {"id": "m", "cost": [0]},
                    dict(id="m", costs=[2], x=3), D(row("m", 2)), {S("id"): "m", "costs": [2]},
                    {"id": "m", S("costs"): [2]}, {"id": "m", 55: [2]}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                front(["q"], [row("z", 2), row("a", 1), bad])

    def test_duration_container_and_length(self):
        for bad in (None, "1", (1,), L([1]), [], [1, 2], {}, False):
            with self.subTest(costs=bad), self.assertRaises(ValueError):
                front(["j"], [dict(id="a", costs=bad)])

    def test_duration_values(self):
        for bad in (-1, 1 << 63, True, False, 0.0, None, {}, [], "2", N(1)):
            with self.subTest(t=bad), self.assertRaises(ValueError):
                front(["j", "a"], [row("a", 1, bad)])


if __name__ == "__main__":
    unittest.main()
