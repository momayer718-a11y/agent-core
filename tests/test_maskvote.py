"""Public interface tests using only the standard library."""

from copy import deepcopy
import json
import unittest

from corework.maskvote import votes


def peer(name="p", columns=(), good=True):
    return {"id": name, "different": list(columns), "gain": good}


def ballot(mask, state, yes=(), no=()):
    return {"mask": mask, "state": state, "gain": list(yes), "other": list(no)}


class Number(int):
    pass


class Sequence(list):
    pass


class Record(dict):
    pass


class Text(str):
    pass


class TestMaskVote(unittest.TestCase):
    def bad(self, *args):
        with self.assertRaises(ValueError):
            votes(*args)

    def test_empty_requests(self):
        self.assertEqual(votes(0, [], []), [])
        self.assertEqual(votes(1, [], [peer()]), [])

    def test_empty_peers(self):
        masks = [[], [1, 0], [], [0]]
        self.assertEqual(votes(2, masks, []), [ballot(m, "unseen") for m in masks])

    def test_zero_columns(self):
        peers = [peer("Z"), peer("B", (), False), peer("a")]
        item = ballot([], "mixed", ["Z", "a"], ["B"])
        self.assertEqual(votes(0, [[], []], peers), [item, item])

    def test_four_states_in_one_call(self):
        masks = [[1], [1, 0], [], [0]]
        peers = [peer("c", [0]), peer("a", [1], False)]
        self.assertEqual(votes(2, masks, peers), [
            ballot([1], "gain", ["c"]), ballot([1, 0], "unseen"),
            ballot([], "mixed", ["c"], ["a"]), ballot([0], "other", [], ["a"])])

    def test_disjoint_not_subset_or_majority(self):
        peers = [peer("zz", [2, 0]), peer("z", [2, 1]), peer("A", [1], False),
                 peer("B", [1]), peer("x", [1], False)]
        self.assertEqual(votes(3, [[0]], peers),
                         [ballot([0], "mixed", ["z", "B"], ["A", "x"])])

    def test_duplicate_combinations_keep_order(self):
        masks = [[2, 0], [0, 2], [2, 0]]
        peers = [peer("1", [1]), peer("2", [0], False), peer("0", [1])]
        self.assertEqual(votes(3, masks, peers),
                         [ballot(m, "gain", ["1", "0"]) for m in masks])

    def test_empty_differences_match_everything(self):
        masks = [[0], [1], [0, 1], []]
        self.assertEqual(votes(2, masks, [peer()]),
                         [ballot(m, "gain", ["p"]) for m in masks])

    def test_largest_width_and_dense_differences(self):
        all_columns = list(reversed(range(12)))
        masks = [[], [11], [0], [4], all_columns]
        peers = [peer("z", all_columns), peer("x", range(11), False)]
        self.assertEqual(votes(12, masks, peers), [
            ballot([], "mixed", ["z"], ["x"]), ballot([11], "other", [], ["x"]),
            ballot([0], "unseen"), ballot([4], "unseen"), ballot(all_columns, "unseen")])

    def test_detached_outputs_and_shared_inputs(self):
        shared = [1, 0]
        rows = [peer("g"), peer("o", [], False),
                {"id": "d", "different": shared, "gain": True}]
        masks = [shared, shared, [0, 1]]
        snapshot = deepcopy((masks, rows))
        result = votes(2, masks, rows)
        gold = deepcopy(result)
        parts = [item[field] for item in result for field in ("mask", "gain", "other")]
        self.assertEqual(len({id(seq) for seq in parts}), 9)
        for seq in parts:
            self.assertIs(type(seq), list)
            self.assertIsNot(seq, shared)
        for field in ("mask", "gain", "other"):
            result[0][field].clear()
        self.assertEqual(result[1:], gold[1:])
        self.assertEqual(snapshot, (masks, rows))
        self.assertEqual(votes(2, masks, rows), gold)
        self.assertEqual(json.loads(json.dumps(gold)), gold)

    def test_no_cache_across_calls(self):
        peers = [peer()]
        self.assertEqual(votes(1, [[0]], peers)[0]["state"], "gain")
        peers[0]["different"].append(0)
        self.assertEqual(votes(1, [[0]], peers)[0]["state"], "unseen")

    def test_identifier_edges(self):
        names = ["0", "a", "A", "9-_z.A", "0"*64, "a."]
        self.assertEqual(votes(0, [[]], [peer(s) for s in names])[0]["gain"], names)
        for name in ("", "a"*65, "-0", "_0", ".0", "a\n", "a\x00", "a/b", "一",
                     "Ａ", "٠", "a b", None, 1, b"a", [], Text("A")):
            self.bad(1, [], [peer(name)])

    def test_invalid_width(self):
        for x in (True, False, -1, 13, 2**64, 1.0, "0", None, [], Number(1)):
            self.bad(x, [], [])

    def test_strict_outer_lists(self):
        for x in (None, 0, {}, (), "", iter(()), Sequence()):
            self.bad(2, x, [])
            self.bad(2, [], x)

    def test_strict_inner_lists(self):
        for x in (None, 0, {}, (), "", range(1), Sequence([1])):
            self.bad(2, [x], [])
            self.bad(2, [], [dict(peer(), different=x)])

    def test_invalid_column(self):
        for x in (False, True, Number(1), -1, 2, 1.0, 2**100, None, "0", [], {}):
            self.bad(2, [[x]], [])
            self.bad(2, [], [peer("ok", [x])])
        self.bad(0, [[0]], [])
        self.bad(0, [], [peer("bad", [0])])
        self.bad(12, [[12]], [])

    def test_duplicate_columns(self):
        self.bad(3, [[1, 0, 1]], [])
        self.bad(3, [[1]], [peer("x", [1, 0, 1])])

    def test_duplicate_id_even_if_filtered_out(self):
        self.bad(2, [[1]], [peer("a", [1]), peer("a", [1, 0], False)])

    def test_gain_is_boolean(self):
        for x in (0, 1, Number(1), 2, [], "true", 0.0, None):
            self.bad(0, [], [peer("x", [], x)])

    def test_peer_shape_and_keys(self):
        sample = peer()
        for bad in (False, None, 0, (), [], Record(sample), dict(sample, extra=0),
                    {1: "p", "different": [], "gain": True}):
            self.bad(1, [], [bad])
        for name in sample:
            self.bad(1, [], [{k: v for k, v in sample.items() if k != name}])
            self.bad(1, [], [{Text(k) if k == name else k: v for k, v in sample.items()}])

    def test_validate_unused_suffix(self):
        self.bad(2, [[], [0], [2]], [])
        for masks in ([], [[]], [[0, 1]]):
            self.bad(2, masks, [peer("a"), peer("b", [], False), peer("x", [2])])

    def test_recursive_arrays_invalid(self):
        nested = []
        nested.append(nested)
        self.bad(1, nested, [])
        self.bad(1, [], [dict(peer(), different=nested)])


if __name__ == "__main__":
    unittest.main()
