"""New work patterns. The only new transport is an unseen FIFO of actual parts."""

import itertools
from collections import deque
from unittest import TestCase

import laboratory
import marks
from hardware import DEVICES
from setup_field import calibration, project

CHECK = TestCase()
PROMPT = "0011110011111111"
LOCAL = (PROMPT, "1001111001111111", "1100111100111111",
         "0010110011111111", "0010100011111111", "0000010011111111", "1110011111111111")
FILLS = ("2222222222222222", "1111111111111111", "2202020202222222")


def worlds():
    for kind, first, depth, local, fill, dry, gate in itertools.product(
            DEVICES, range(2), range(3), LOCAL, FILLS, (False, True), ("direct", "outside")):
        yield {"kind": kind, "first": first, "local": local, "demand": PROMPT,
               "offers": fill[:10] + "000000" if dry else fill, "base_offers": fill,
               "gate": gate, "stop": dry, "capacity": 3, "depth": depth}


def freeze():
    return calibration(3, ["J", "K"], {
        "single": ["point", 0], "all_spans": ["span", 0],
        "allow_one": ["span", 1], "allow_two": ["span", 2]}, 2)


class Forwarder:
    def __init__(self, case):
        self.depth = case["depth"]
        self.buffers = {case["first"]: deque(), 2: deque()}

    def move(self, t, demand, local, first, stock):
        jobs = [local, local, 0]
        for line, buffer in self.buffers.items():
            if demand:
                jobs[line] = not buffer
            else:
                jobs[line] = len(buffer) < self.depth
        moved = stock("take", jobs)
        pieces = moved.copy()
        for line, buffer in self.buffers.items():
            if demand:
                if buffer:
                    CHECK.assertIsNone(moved[line])
                    pieces[line] = buffer.popleft()
            else:
                if moved[line] is not None:
                    buffer.append(moved[line])
                pieces[line] = None
            CHECK.assertLessEqual(len(buffer), self.depth)
        return moved, pieces


def run(policy, progress=None):
    data = laboratory.measure(policy, worlds(), factory=Forwarder, progress=progress)
    CHECK.assertEqual(len(data), 1008)
    times, totals = marks.score(data, policy, project)
    by_depth = {}
    for depth in range(3):
        part = [r for r in data if r["case"]["depth"] == depth]
        CHECK.assertEqual(len(part), 336)
        by_depth[str(depth)] = marks.score(part, policy, project)[1]
    return {"ledger": data, "times": times, "totals": totals, "depths": by_depth}
