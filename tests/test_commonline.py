"""Contract tests for per-source explanations and their limits."""

from copy import deepcopy
import json
import unittest

from corework.commonline import stable

MAX = (1 << 63) - 1


def example():
    return [{"t2": 2, "t10": 1},
            {"r2": ["z", 3], "r10": ["z", 2], "s": ["a", 2]},
            {"z": [1, 2], "a": [0, 1]}, {"a": 2, "z": 4}]


class Interpretation(unittest.TestCase):
    def test_empty(self):
        result = stable({}, {"x":["B",2]}, {"B":[0,9], "A":[0,0]}, {})
        self.assertEqual(result, {"A":{}, "B":{}})
        self.assertEqual(list(result), ["A","B"])
        self.assertIsNot(result["A"], result["B"])

    def test_unknown_complete_through(self):
        self.assertEqual(stable({"a":0}, {"b":["s",0]}, {"s":[0,0]}, {}),
                         {"s":{"a":None}})

    def test_inclusive_deadline_and_correction(self):
        args = [{"t":4}, {}, {"s":[2,5]}]
        self.assertEqual(stable(*args, {"s":8}), {"s":{"t":None}})
        self.assertEqual(stable(*args, {"s":9}), {"s":None})
        complete = {"s":9}
        self.assertEqual(stable(args[0], {"r":["s",9]}, args[2], complete), {"s":{"t":"r"}})

    def test_same_tick_and_both_endpoints(self):
        self.assertEqual(stable({"a":1,"b":2}, {"x":["s",1],"y":["s",5]},
                                {"s":[0,3]}, {"s":5}), {"s":{"a":"x","b":"y"}})
        for t in (2,6):
            self.assertEqual(stable({"t":2}, {"r":["s",t]}, {"s":[1,3]}, {"s":5}), {"s":None})

    def test_open_preferred_even_with_returns(self):
        self.assertEqual(stable({"a":0,"b":1}, {"r":["s",1],"v":["s",2]},
                                {"s":[0,1]}, {"s":1}), {"s":{"a":"r","b":None}})

    def test_independent_possible_late_returns(self):
        self.assertEqual(stable({"x":8,"z":8}, {}, {"s":[2,2]}, {"s":9}),
                         {"s":{"x":None,"z":None}})

    def test_no_reuse_and_nested_none(self):
        takes = {"x":0,"y":0}
        returns = {"r":["s",1]}
        windows = {"s":[0,1],"v":[1,1]}
        self.assertEqual(stable(takes,returns,windows,{"s":1}),
                         {"s":None, "v":{"x":None,"y":None}})

    def test_no_cross_source_borrowing(self):
        self.assertEqual(stable({"x":1,"y":2},{"u":["s",1],"v":["t",2]},
                                {"s":[0,0],"t":[0,0]},{"s":2,"t":2}), {"s":None,"t":None})

    def test_tie_and_extra_returns(self):
        got = stable({"t2":1,"t10":1},
                     {"A":["s",1],"r2":["s",2],"r10":["s",2],"r0":["s",3]},
                     {"s":[1,2]}, {"s":3})
        self.assertEqual(got, {"s":{"t10":"r10","t2":"r2"}})
        self.assertEqual(list(got["s"]), ["t10","t2"])

    def test_chronological_not_identifier_greedy(self):
        self.assertEqual(stable({"a":1,"b":0}, {"u":["s",1],"v":["s",0]},
                                {"s":[0,1]}, {"s":2}), {"s":{"a":"u","b":"v"}})

    def test_insertion_order_and_json_round_trip(self):
        args = example()
        expected = {"a":{"t10":"s","t2":None}, "z":{"t10":"r10","t2":"r2"}}
        for mask in range(16):
            variant = [dict(reversed(list(d.items()))) if mask>>i&1 else d for i,d in enumerate(args)]
            got = stable(*json.loads(json.dumps(variant)))
            self.assertEqual(got, expected)
            self.assertEqual(json.dumps(got), json.dumps(expected))

    def test_privacy_of_returned_mutables(self):
        args = example()
        saved = deepcopy(args)
        got = stable(*args)
        got["a"]["t10"] = "modified"
        got["z"].clear()
        self.assertEqual(saved, args)
        self.assertEqual(stable(*args)["a"]["t10"], "s")

    def test_exact_upper_limit_and_overlapping_source_namespace(self):
        self.assertEqual(stable({"k":MAX-1}, {"r":["k",MAX]}, {"k":[1,1]}, {"k":MAX}),
                         {"k":{"k":"r"}})
        self.assertEqual(stable({"t":0}, {"s":["s",MAX]}, {"s":[MAX,MAX]}, {"s":MAX}),
                         {"s":{"t":"s"}})

    def test_dense_without_graph_expansion(self):
        count = 20000
        takes = {"t"+str(i):i for i in range(count)}
        returns = {"r"+str(i):["s",count+i] for i in range(count)}
        answer = stable(takes,returns,{"s":[0,2*count]}, {"s":3*count})
        self.assertEqual(answer["s"], {"t"+str(i):"r"+str(i) for i in range(count)})


class Invalid(unittest.TestCase):
    def reject(self, *args):
        saved = deepcopy(args)
        with self.assertRaises(ValueError):
            stable(*args)
        self.assertEqual(saved, args)

    def test_top_level(self):
        for bad in (None, True, 0, 1.0, [], "x", ()):
            for index in range(4):
                args = example()
                args[index] = bad
                self.reject(*args)
        self.reject({}, {}, {}, {})

    def test_every_identifier(self):
        for bad in ("", "_a", "a+", "-q", ".q", "a/b", "a ", "s\n", "Ｑ", "文",
                    "a"*65, "a\x00", False, None, 0, 1.5):
            with self.subTest(bad=bad):
                self.reject({bad:0}, {}, {"s":[0,0]}, {})
                self.reject({}, {bad:["s",1]}, {"s":[0,0]}, {})
                self.reject({}, {"r":[bad,0]}, {"s":[0,0]}, {})
                self.reject({}, {}, {bad:[0,1]}, {})
                self.reject({}, {}, {"s":[0,1]}, {bad:0})
        key = "a1_-."+"z"*59
        self.assertEqual(stable({key:0},{},{key:[1,2]},{}), {key:{key:None}})

    def test_noninteger_and_range(self):
        for bad in (-1, MAX+1, True, False, 1.0, "0", None, [], {}):
            self.reject({"a":bad},{},{"s":[0,0]}, {})
            self.reject({},{"v":["s",bad]},{"s":[0,0]}, {})
            self.reject({},{},{"s":[bad,MAX]}, {})
            self.reject({},{},{"s":[0,bad]}, {})
            self.reject({},{},{"s":[0,0]},{"s":bad})

    def test_malformed_pairs(self):
        for bad in (None, "s1", {}, ["s"], ["s",0,"extra"], ("s",0), [[],1], [0,1]):
            self.reject({}, {"k":bad}, {"s":[0,0]}, {})
        for bad in (None, {}, "01", [], [1], [2,1], (0,2), [0,1,1]):
            self.reject({}, {}, {"s":bad}, {})

    def test_unknown_sources_and_collisions(self):
        self.reject({"t":0},{"t":["s",1]},{"s":[1,1]}, {})
        self.reject({},{"r":["q",0]},{"s":[0,2]}, {})
        self.reject({}, {}, {"s":[1,1]}, {"x":0})

    def test_deadline_overflow_even_if_unsealed(self):
        self.reject({"a":1}, {}, {"s":[0,MAX]}, {})
        self.reject({"a":0,"b":MAX}, {}, {"t":[0,0],"s":[1,1]}, {"t":0})

    def test_bad_tail_after_already_impossible(self):
        self.reject({"a":1}, {"r":["v",0]}, {"s":[0,0]}, {"s":9})
        self.reject({"a":1}, {}, {"s":[0,0],"b":[0,1]}, {"s":9,"b":None})


if __name__ == "__main__":
    unittest.main()
