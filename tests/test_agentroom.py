"""Local participants, append-only exchange and independent native inspection."""

import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from agentroom.engine import MAX_EVENTS, MAX_NOTE, MAX_TEXT, manifest
from agentroom.example import example
from agentroom.storage import Session, advance, checkout, create, load, native
from corework.contract import canonical, fingerprint
from corework.workspace import Workspace


class Team(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root / "试用 room.json"
        self.copy = self.root / "other.json"
        self.first = create(self.path, example())
        self.lin = Session(self.path, "lin")
        self.qiao = Session(self.path, "qiao")
        self.ro = Session(self.path, "observer")

    def delivery(self, item="count", text="第一版", user=None):
        by = user or self.lin
        token = by.call("read", {"item": item})["token"]
        return by.call("submit", {"item": item, "token": token, "text": text})

    def answer(self, item="count", verdict="accept", message="checked", user=None):
        to = user or self.qiao
        card = to.call("read", {"item": item})
        return to.call(
            "review",
            {
                "item": item,
                "token": card["token"],
                "digest": card["current"]["digest"],
                "verdict": verdict,
                "feedback": message,
            },
        )

    def test_role_bound_and_passive(self):
        self.assertEqual(self.lin.call("status", {})["mine"], ["count"])
        self.assertEqual(self.qiao.call("status", {})["mine"], [])
        self.assertNotIn("submit", self.ro.tools)
        self.assertIsNone(self.ro.call("read", {"item": "count"})["token"])
        with self.assertRaises(ValueError):
            Session(self.path, "stranger")
        before = self.path.read_bytes()
        for who in (self.ro, self.qiao):
            with self.assertRaises(ValueError):
                who.call(
                    "submit",
                    {
                        "item": "count",
                        "token": self.lin.call("read", {"item": "count"})["token"],
                        "text": "external",
                    },
                )
        self.assertEqual(before, self.path.read_bytes())
        self.delivery()
        ticket = self.qiao.call("read", {"item": "count"})
        with self.assertRaises(ValueError):
            self.lin.call(
                "review",
                {
                    "item": "count",
                    "token": ticket["token"],
                    "digest": ticket["current"]["digest"],
                    "verdict": "accept",
                    "feedback": "self",
                },
            )
        self.assertEqual(self.ro.call("status", {})["mine"], [])

    def test_exact_text_and_receipt(self):
        text = "表格\t3 件\r\n带有繁体、Emoji 🌼 和 e\u0301。\n"
        receipt = self.delivery(text=text)
        card = self.qiao.call("read", {"item": "count"})
        self.assertEqual(card["current"]["text"], text)
        self.assertEqual(card["current"]["digest"], receipt["digest"])
        before = self.path.read_bytes()
        with self.assertRaises(ValueError):
            self.qiao.call(
                "review",
                {
                    "item": "count",
                    "token": card["token"],
                    "digest": "f" * 64,
                    "verdict": "accept",
                    "feedback": "ok",
                },
            )
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual(self.answer()["state"], "verified")

    def test_repair_then_reopen_propagates(self):
        self.delivery()
        self.assertEqual(self.answer(verdict="return", message="缺一项")["state"], "stale")
        self.assertEqual(
            self.lin.call("read", {"item": "count"})["recent"][-1]["feedback"], "缺一项"
        )
        self.assertFalse(self.lin.call("read", {"item": "handoff"})["same_topic"])
        self.assertEqual(self.delivery(text="已补齐")["revision"], 2)
        self.answer()
        b = self.qiao.call("read", {"item": "handoff"})
        self.assertEqual(b["action"], "submit")
        self.assertEqual(b["verified_inputs"]["count"]["text"], "已补齐")
        self.assertEqual(b["same_topic"][0]["feedback"], "checked")
        self.delivery("handoff", "交接稿", self.qiao)
        self.assertTrue(self.answer("handoff", user=self.lin)["complete"])
        p = self.qiao.call("read", {"item": "count"})
        self.qiao.call(
            "reopen", {"item": "count", "token": p["token"], "feedback": "材料已更改"}
        )
        for u in [self.lin, self.qiao]:
            c = u.call("read", {"item": "handoff"})
            self.assertFalse(c["complete"])
            self.assertEqual(c["action"], "read")
            self.assertEqual(c["missing_inputs"], ["count"])
            self.assertEqual(c["verified_inputs"], {})
            self.assertEqual(c["same_topic"], [])
        self.delivery(text="第三版")
        self.answer()
        self.assertEqual(self.qiao.call("status", {})["mine"], ["handoff"])
        self.assertEqual(self.delivery("handoff", "交接稿", self.qiao)["revision"], 2)
        self.assertTrue(self.answer("handoff", user=self.lin)["complete"])

    def test_different_topic_is_not_a_precedent(self):
        config = example()
        config["items"][1]["topic"] = "separate"
        create(self.copy, config)
        self.delivery(user=Session(self.copy, "lin"))
        self.answer(user=Session(self.copy, "qiao"))
        card = Session(self.copy, "qiao").call("read", {"item": "handoff"})
        self.assertEqual(list(card["verified_inputs"]), ["count"])
        self.assertEqual(card["same_topic"], [])

    def test_stale_writes_and_identical_retry(self):
        req = {
            "item": "count",
            "token": self.lin.call("read", {"item": "count"})["token"],
            "text": "x",
        }
        first = self.lin.call("submit", req)
        self.answer()
        before = self.path.read_bytes()
        repeated = Session(self.path, "lin").call("submit", req)
        self.assertTrue(repeated["replayed"])
        self.assertEqual(repeated["checkpoint"], first["checkpoint"])
        self.assertEqual(repeated["live"]["state"], "verified")
        with self.assertRaises(ValueError):
            self.lin.call("submit", {**req, "text": "changed"})
        self.assertEqual(self.path.read_bytes(), before)

    def test_unrelated_write_requires_reread(self):
        config = example()
        config["items"][1]["after"] = []
        create(self.copy, config)
        q = Session(self.copy, "qiao")
        token = q.call("read", {"item": "handoff"})["token"]
        self.delivery(user=Session(self.copy, "lin"))
        with self.assertRaisesRegex(ValueError, "stale"):
            q.call("submit", {"item": "handoff", "token": token, "text": "old"})
        self.assertEqual(self.delivery("handoff", "fresh", q)["events"], 2)

    def test_no_implicit_instructions_or_paths(self):
        before = self.path.read_bytes()
        for args in (
            {"item": "../file"},
            {"item": "count", "path": "other"},
            {"item": "count", "actor": "lin"},
        ):
            with self.assertRaises(ValueError):
                self.qiao.call("read", args)
        for value in ["", "\n", 1, True, None, "A\0B", "\x1b[2J", "x" * (MAX_TEXT + 1)]:
            with self.assertRaises(ValueError):
                self.delivery(text=value)
        self.assertEqual(before, self.path.read_bytes())
        self.delivery(text="x" * MAX_TEXT)
        with self.assertRaises(ValueError):
            self.answer(message="a" * (MAX_NOTE + 1))

    def test_exchanges_independent_copies(self):
        pin = self.first["checkpoint"]
        checkout(self.path, self.copy, pin)
        with self.assertRaises(FileExistsError):
            checkout(self.path, self.copy)
        new = self.delivery(user=Session(self.copy, "lin", pin))
        old = self.path.read_bytes()
        with self.assertRaises(ValueError):
            advance(self.path, self.copy, pin)
        with self.assertRaises(ValueError):
            advance(self.path, self.copy, new["checkpoint"], sender="qiao")
        self.assertEqual(old, self.path.read_bytes())
        got = advance(self.path, self.copy, new["checkpoint"], sender="lin")
        self.assertEqual(got["checkpoint"], new["checkpoint"])
        self.assertEqual(self.path.read_bytes(), self.copy.read_bytes())
        self.assertEqual(got, advance(self.path, self.copy, new["checkpoint"]))
        self.answer()
        with self.assertRaises(ValueError):
            advance(self.path, self.copy, new["checkpoint"])

    def test_unrelated_and_conflicting_copies(self):
        checkout(self.path, self.copy)
        self.delivery(text="left")
        other = self.delivery(text="right", user=Session(self.copy, "lin"))
        pair = [p.read_bytes() for p in [self.path, self.copy]]
        with self.assertRaises(ValueError):
            advance(self.path, self.copy, other["checkpoint"])
        self.assertEqual(pair, [p.read_bytes() for p in [self.path, self.copy]])
        unrelated = self.root / "third"
        create(unrelated, example())
        with self.assertRaises(ValueError):
            advance(unrelated, self.copy, other["checkpoint"])

    def test_session_and_known_pin_against_rollback(self):
        old = self.path.read_bytes()
        new = self.delivery()
        self.path.write_bytes(old)
        with self.assertRaises(ValueError):
            self.lin.call("status", {})
        with self.assertRaises(ValueError):
            Session(self.path, "lin", new["checkpoint"])
        self.assertEqual(Session(self.path, "lin").call("status", {})["events"], 0)

    def test_modified_or_corrupt_persistence(self):
        self.delivery()
        snap = load(self.path)
        wrong = deepcopy(snap)
        wrong["events"][0]["args"]["text"] = "swapped"
        bad = deepcopy(snap)
        event = deepcopy(bad["events"][0])
        event["actor"] = "qiao"
        bad["events"] = [event]
        bad["checkpoint"] = fingerprint([self.first["checkpoint"], event])
        for obj in [
            wrong,
            bad,
            {**snap, "events": snap["events"] * 2},
            {**snap, "events": [None]},
            {**snap, "events": [None] * (MAX_EVENTS + 1)},
        ]:
            self.copy.write_bytes(canonical(obj))
            with self.assertRaises(ValueError):
                Session(self.copy, "lin")
        for raw in [b'{"name":1,"name":2}', b'{"x":NaN}', b"\x80", b'"broken']:
            self.copy.write_bytes(raw)
            with self.assertRaises(ValueError):
                load(self.copy)

    def test_bound_file_and_failed_replace(self):
        original = self.path.read_bytes()
        self.copy.symlink_to(self.path)
        with self.assertRaises(OSError):
            Session(self.copy, "lin")
        self.copy.unlink()
        os.link(self.path, self.copy)
        with self.assertRaises(ValueError):
            Session(self.copy, "lin")
        self.copy.unlink()
        with self.assertRaises(FileExistsError):
            create(self.path, example())
        with (
            patch("agentroom.storage.os.replace", side_effect=OSError("held")),
            self.assertRaises(OSError),
        ):
            self.delivery()
        self.assertEqual(original, self.path.read_bytes())
        self.assertFalse(list(self.root.glob(".agentroom-*")))

    def test_simultaneous_writers(self):
        token = self.lin.call("read", {"item": "count"})["token"]
        barrier = Barrier(2)

        def compete(text):
            who = Session(self.path, "lin")
            barrier.wait(timeout=8)
            try:
                return who.call("submit", {"item": "count", "text": text, "token": token})[
                    "events"
                ]
            except ValueError:
                return 0

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(compete, ["left", "right"])), [0, 1])
        self.assertEqual(self.ro.call("status", {})["events"], 1)

    def test_native_workspace_independent_view(self):
        self.delivery()
        self.answer()
        other = self.root / "core"
        snap = native(self.path, other)
        view = Workspace(other, since=snap["core_checkpoint"]).status()
        self.assertEqual(view["summary"]["reusable"], ["count"])
        self.assertEqual(view["summary"]["next"], ["handoff"])
        (other / "text-0.txt").write_text("modified", encoding="utf-8")
        self.assertFalse(Workspace(other).status()["summary"]["reusable"])
        self.assertEqual(self.qiao.call("read", {"item": "count"})["state"], "verified")
        with self.assertRaises(FileExistsError):
            native(self.path, other)

    def test_bad_manifest(self):
        for change in (
            {"after": ["handoff"]},
            {"after": ["undeclared"]},
            {"by": "QIAO"},
            {"topic": "a/b"},
            {"title": None},
            {"by": "observer"},
            {"id": "../foo"},
            {"to": 2},
            {"extra": 1},
            {"brief": ""},
        ):
            doc = example()
            doc["items"][0].update(change)
            with self.assertRaises(ValueError):
                manifest(doc)

    def test_cached_reads_still_check_contents(self):
        first = self.lin.call("read", {"item": "count"})
        first["task"]["by"] = "forged"
        self.assertEqual(self.lin.call("read", {"item": "count"})["task"]["by"], "lin")
        self.delivery()
        self.assertEqual(self.qiao.call("read", {"item": "count"})["current"]["text"], "第一版")
        changed = load(self.path)
        changed["events"][0]["args"]["text"] = "pretend the pin was unchanged"
        self.path.write_bytes(canonical(changed))
        for s in (self.lin, self.qiao):
            with self.assertRaises(ValueError):
                s.call("status", {})

    def test_exact_native_replay_at_every_step(self):
        from agentroom.storage import loaded

        def compare():
            with loaded(self.path) as compact, loaded(self.path, full=True) as reference:
                self.assertEqual(compact.view, reference.view)
                self.assertEqual(compact.pins, reference.pins)
                for name in ("lin", "qiao", "observer"):
                    for k in ("count", "handoff"):
                        self.assertEqual(
                            compact.call(name, "read", {"item": k}),
                            reference.call(name, "read", {"item": k}),
                        )

        compare()
        self.delivery()
        compare()
        self.answer(verdict="return", message="请补数量")
        compare()
        self.delivery(text="5")
        compare()
        self.answer()
        compare()
        self.delivery("handoff", "已接续", self.qiao)
        compare()
        self.answer("handoff", user=self.lin)
        compare()
        token = self.qiao.call("read", {"item": "count"})["token"]
        self.qiao.call("reopen", {"item": "count", "token": token, "feedback": "新证据"})
        compare()

    def test_pending_child_during_parent_update(self):
        self.delivery()
        self.answer()
        self.delivery("handoff", "depends on edition one", self.qiao)
        t = self.lin.call("read", {"item": "handoff"})["token"]
        k = self.qiao.call("read", {"item": "count"})["token"]
        self.qiao.call("reopen", {"item": "count", "token": k, "feedback": "check again"})
        card = self.lin.call("read", {"item": "handoff"})
        self.assertEqual(card["action"], "read")
        self.assertEqual(card["missing_inputs"], ["count"])
        self.delivery(text="edition two")
        self.answer()
        # A receipt for the previous dependent output cannot establish current reuse.
        with self.assertRaises(ValueError):
            self.lin.call(
                "review",
                {
                    "item": "handoff",
                    "token": t,
                    "digest": card["current"]["digest"],
                    "feedback": "old",
                    "verdict": "accept",
                },
            )
        current = self.lin.call("read", {"item": "handoff"})
        self.assertEqual(current["current"]["based_on"], {"count": 1})
        self.assertEqual(current["changed_since_submission"], ["count"])
        with self.assertRaisesRegex(ValueError, "upstream changed"):
            self.answer("handoff", user=self.lin)
        result = self.answer("handoff", user=self.lin, verdict="return")
        self.assertFalse(result["complete"])
        self.assertEqual(result["state"], "stale")
        self.assertEqual(self.qiao.call("status", {})["mine"], ["handoff"])
