"""Prequential host. A closed prefix is committed before its next request is used."""

from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
import json
from math import lcm
from pathlib import Path
import subprocess
import sys

from mechanisms import ALPHABET, FAMILIES, physical, scenarios, training

ROOT = Path(__file__).resolve().parent
POLICIES = ("one", "three", "mute", "onsite", "react", "none", "all")
FIELDS = ("runs", "ticks", "readable", "unanswered", "pending", "first_runs", "clean_runs",
          "old_wrong", "old_correct", "withheld", "saved", "cost", "kept", "remaining",
          "clean_cost", "early", "onsite", "post", "passed_T", "lead_sum", "lead_positive",
          "matched_first_units", "matched_saved_units", "no_basis", "no_basis_T")


def csv(rows):
    return "".join(",".join(map(str, row)) + "\n" for row in rows)


def packed(obj):
    return json.dumps(obj, separators=(",", ":"))


def hexdigits(n):
    return format(n, "x")


def combine(items):
    return "".join(map(str, items))


class Run:
    __slots__ = ("word", "mode", "at", "normal", "shadow", "log", "old", "truth", "gauge",
                 "wrong", "failed", "one", "three", "mute", "free", "react", "no_full",
                 "no_main", "no_free", "pick", "ranges")

    def __init__(self, word, mode, at):
        self.word, self.mode, self.at = word, mode, at
        self.normal = self.shadow = self.wrong = self.failed = 0
        self.one = self.three = self.mute = self.free = self.react = 0
        self.no_full = self.no_main = self.no_free = 0
        self.log = self.old = self.truth = self.gauge = ""
        self.pick = None
        self.ranges = []

    def lock(self, t, advice):
        # The desk sees the request only here. No current reply has been generated.
        self.ranges.append(advice)
        q = int(self.word[t-1])
        self.pick = q, (advice[0] >> q) & 1
        bit = 1 << (t-1)
        if (advice[1] >> q) & 1:
            self.one |= bit
        if (advice[2] >> q) & 1:
            self.three |= bit
        if (advice[3] >> q) & 1:
            self.mute |= bit
        if (self.failed >> q) & 1:
            self.react |= bit
        self.no_full |= bit * advice[4]
        self.no_main |= bit * advice[5]
        if len(advice) > 7:
            if (advice[7] >> q) & 1:
                self.free |= bit
            self.no_free |= bit * advice[8]
        return q * 8 + self.pick[1] * 4 + 2 * bool(self.one & bit) + bool(self.react & bit)

    def reveal(self, t, table):
        q, proposal = self.pick
        nominal, _, self.normal = table[self.normal][q]
        if nominal != proposal:
            raise ValueError("empirical forecast departed from original mechanism")
        change = ((self.mode in ("single", "decoy") and t == self.at)
                  or (self.mode == "double" and self.at <= t < self.at+2))
        y, g, self.shadow = table[self.shadow][q ^ (2 if change else 0)]
        if self.mode == "decoy":
            y = nominal
        if self.mode == "switch" and t >= self.at and q & 1:
            y = 1-y
        self.old += str(proposal)
        self.truth += str(y)
        self.gauge += str(g)
        self.log += ALPHABET[8*q + 4*y + g]
        if y != proposal:
            self.wrong |= 1 << (t-1)
            self.failed |= 1 << q

    def flags(self):
        return (self.one, self.three, self.mute, self.one, self.react, 0,
                (1 << len(self.word))-1, self.free)

    def unsupported(self):
        return (self.no_full, self.no_full, self.no_main, self.no_full, 0, 0, 0, self.no_free)

    def row(self, extended):
        parts = [self.one, self.three, self.mute, self.react, self.no_full, self.no_main]
        if extended:
            parts.extend([self.free, self.no_free])
        return (self.word, self.mode, self.at, self.old, self.truth, self.gauge,
                *map(hexdigits, parts), (self.wrong & -self.wrong).bit_length())


def batches(kind, runs, config, horizon, book):
    table, physical_split = physical(kind)
    cmd = [sys.executable, "-I", "-B", str(ROOT / "observer.py")]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as worker:
        print(packed(config), file=worker.stdin, flush=True)
        for t in range(1, horizon+1):
            logs = sorted({run.log for run in runs})
            print(packed(logs), file=worker.stdin, flush=True)
            packet = worker.stdout.readline()
            if not packet:
                raise RuntimeError("reader quit before committing")
            results = json.loads(packet)
            # The two append-only in-memory records separate pre-request, on-site and feedback.
            encoded = packed([logs, results]).encode()
            receipt = sha256(encoded).hexdigest()
            book.before.append((kind, t, len(runs), len(logs), receipt))
            advice = dict(zip(logs, results, strict=True))
            if horizon == 6:
                book.history.extend((kind, t, log or "-", *row) for log, row in advice.items())
            locked = bytes(run.lock(t, advice[run.log]) for run in runs)
            book.after_request.append((kind, t, sha256(locked).hexdigest()))
            for run in runs:
                if run.mode in ("single", "double"):
                    # The post-hoc evaluator is alone in knowing the two physical states.
                    true_word = physical_split[run.normal, run.shadow]
                    if len(true_word) > min(3, horizon-t+1):
                        true_word = "-"
                    seen = advice[run.log][6]
                    book.boundary[kind, run.mode, true_word, seen] += 1
                run.reveal(t, table)
        worker.stdin.close()
        if worker.wait():
            raise RuntimeError("reader failed")


class Book:
    def __init__(self, horizon):
        self.h = horizon
        self.scale = lcm(*range(1, horizon+1))
        self.policies = POLICIES + (("free",) if horizon == 12 else ())
        self.before = [("device", "tick", "runs", "distinct", "frozen_sha256")]
        self.after_request = [("device", "tick", "onsite_sha256")]
        self.history = [("device", "tick", "log", "old", "one", "three", "mute", "no_full",
                         "no_main", "witness")]
        self.boundary = Counter()
        self.totals = defaultdict(Counter)
        self.leads = Counter()
        self.paired = Counter()
        self.example = {}
        self.raw = defaultdict(list)

    def account(self, kind, run, masks, initial_measure=False):
        error = run.wrong
        first = error & -error
        n = error.bit_count()
        positions = [(m, self.scale//m.bit_count()) for m in masks if m]
        readable = (masks[1] | masks[3]).bit_count()
        for policy, held, missing in zip(self.policies, run.flags(), run.unsupported()):
            saved = (held & error).bit_count()
            stops = held.bit_count()
            cost = stops - saved
            hit = int(bool(first & held))
            at = hit if policy == "onsite" else 0
            post = int(bool(first) and policy == "react")
            early = hit - at
            lead = 0
            if early:
                if initial_measure:
                    # Retain the first-pass error: counting actual adjacent stops.
                    prev = first >> 1
                    while held & prev:
                        lead += 1
                        prev >>= 1
                else:
                    index = first.bit_length() - 1
                    target = 1 << int(run.word[index])
                    for i in range(index-1, -1, -1):
                        if policy != "all":
                            col = {"one": 1, "three": 2, "mute": 3, "free": 7}[policy]
                            if not run.ranges[i][col] & target:
                                break
                        lead += 1
                self.leads[kind, run.mode, policy, lead] += 1
            expected_hit = expected_saved = 0
            if error and held:
                for group, step in positions:
                    chance = (held & group).bit_count() * step
                    expected_hit += chance * bool(group & first)
                    expected_saved += chance * (group & error).bit_count()
            values = (1, self.h, readable, 0, 0, bool(first), not first,
                      n, self.h-n, stops, saved, cost, self.h-n-cost, n-saved,
                      0 if first else cost, early, at, post, bool(first)-hit, lead, lead > 0,
                      expected_hit, expected_saved, missing.bit_count(), bool(missing & first))
            self.totals[kind, run.mode, policy].update(dict(zip(FIELDS, values, strict=True)))
            if policy in ("one", "three", "free"):
                case = ("lead" + str(lead) if hit else "passed") if first else ("false" if held else "clean")
                key = kind, run.mode, policy, case
                self.example.setdefault(key, (run.word, run.at, run.old, run.truth, run.gauge,
                                              first.bit_length(), hexdigits(held)))

    def collect(self, kind, runs, initial=None):
        groups = {}
        for run in runs:
            if run.word not in groups:
                m = [0]*4
                for index, q in enumerate(map(int, run.word)):
                    m[q] |= 1 << index
                groups[run.word] = m
            self.account(kind, run, groups[run.word])
            if initial is not None:
                initial.account(kind, run, groups[run.word], True)
            category = run.mode if self.h == 12 else "all"
            self.raw[kind, category].append(run.row(self.h == 12))
            if run.mode == "single":
                actual = run
            if run.mode == "decoy":
                if (actual.word, actual.at) != (run.word, run.at) or run.wrong:
                    raise ValueError("bad paired control")
                first = actual.wrong & -actual.wrong
                end = first.bit_length()-1 if first else self.h
                if actual.log[:end] != run.log[:end]:
                    raise ValueError("different prehistories")
                if first:
                    for k, left, right in zip(self.policies, actual.flags(), run.flags()):
                        if (left ^ right) & ((first << 1)-1):
                            raise ValueError("paired decisions changed before reveal")
                        self.paired[kind, k, int(bool(first & left)), int(bool(first & right))] += 1

    def results(self):
        total = [("device", "mode", "policy", "scale", *FIELDS)]
        for key, row in sorted(self.totals.items()):
            total.append((*key, self.scale, *(row[f] for f in FIELDS)))
        examples = [("device", "mode", "policy", "case", "word", "at", "old", "actual", "gauge",
                     "first", "holds_hex")]
        examples.extend((*key, *v) for key, v in sorted(self.example.items()))
        sheets = {"before": self.before, "onsite": self.after_request, "scores": total, "examples": examples}
        if self.h == 6:
            sheets["advice"] = self.history
        for name, fields, counts in [
            ("leads", ("device", "mode", "policy", "ticks"), self.leads),
            ("paired", ("device", "policy", "hit", "false_stop"), self.paired),
            ("boundary", ("device", "mode", "physical", "observed"), self.boundary),
        ]:
            sheets[name] = [(*fields, "cases")] + [(*key, n) for key, n in sorted(counts.items())]
        header = ("word", "mode", "at", "old", "actual", "gauge", "one", "three", "mute", "react",
                  "no_full", "no_main")
        if self.h == 12:
            header += ("free", "no_free")
        for key, data in self.raw.items():
            sheets["_".join(key)] = [(*header, "first"), *data]
        return {name + str(self.h) + ".csv": csv(sheet) for name, sheet in sheets.items()}


def records():
    book = Book(6)
    initial = Book(6)
    old = [("device", "tape")]
    for kind in FAMILIES:
        tapes = training(kind)
        old.extend((kind, v) for v in tapes)
        conditions = scenarios(6, range(1, 7), 4, False)
        runs = [Run(combine(w), mode, at) for w in product(range(4), repeat=6) for mode, at in conditions]
        batches(kind, runs, {"old": tapes}, 6, book)
        book.collect(kind, runs, initial)
    first = {"first_"+k: v for k, v in initial.results().items()
             if k in ("scores6.csv", "leads6.csv", "examples6.csv")}
    return {"old.csv": csv(old), **book.results(), **first}


if __name__ == "__main__":
    for name, body in records().items():
        print(name, body.count("\n")-1, len(body))
        path = ROOT / name
        if path.exists() and path.read_bytes() != body.encode():
            raise ValueError("existing evidence differs", name)
        if not path.exists():
            path.write_text(body, encoding="utf-8")
