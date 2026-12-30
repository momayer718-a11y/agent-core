"""The same tools are reachable from a generated stdio launcher and a plain CLI."""

import io
import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from agentroom.clients import argv, connection, enter, format_config
from agentroom.example import example
from agentroom.pack import build
from agentroom.stdio import LIMIT, VERSIONS, Transport, serve
from agentroom.storage import Session, create


def request(number, method, params=None):
    msg = {"jsonrpc": "2.0", "method": method}
    if number is not None:
        msg["id"] = number
    if params is not None:
        msg["params"] = params
    return msg


def init(version=VERSIONS[0]):
    return [
        request(
            1,
            "initialize",
            {
                "clientInfo": {"name": "room-test", "version": "1"},
                "protocolVersion": version,
                "capabilities": {},
            },
        ),
        request(None, "notifications/initialized"),
    ]


def wire(messages):
    return b"".join(json.dumps(m).encode() + b"\n" for m in messages)


def run_tools(t, op, args):
    return t.handle(request("op", "tools/call", {"name": "room_" + op, "arguments": args}))


class Bridge(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="跨端 ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / '中文 "任务" .json'
        self.snapshot = create(self.path, example())

    def ready(self, who="lin", version=VERSIONS[0]):
        t = Transport(Session(self.path, who))
        hello, notice = init(version)
        resp = t.handle(hello)
        self.assertEqual(
            resp["result"]["protocolVersion"], version if version in VERSIONS else VERSIONS[0]
        )
        self.assertIsNone(t.handle(notice))
        return t

    def test_negotiation_methods_and_lifecycle(self):
        t = Transport(Session(self.path, "lin"))
        self.assertIn("error", t.handle(request(1, "tools/list")))
        self.assertEqual(t.handle(request(1, "ping"))["result"], {})
        self.assertIn("error", t.handle(request(1, "initialize", {})))
        self.assertIsNone(t.handle(request(None, "notifications/initialized")))
        self.assertIn("error", t.handle(request(1, "tools/list")))
        t = self.ready(version="future")
        self.assertIn("error", t.handle(init()[0]))
        self.assertEqual(t.handle(request(3, "resources/list"))["error"]["code"], -32601)
        self.assertIn("error", t.handle(request(True, "ping")))
        self.assertIn("error", t.handle(request(4, "tools/list", {"cursor": "old"})))
        self.assertIn(
            "error",
            t.handle(request(4, "tools/call", {"name": "room_status", "path": "other"})),
        )
        self.assertIsNone(t.handle(request(None, "notifications/cancelled")))

    def test_read_only_observer(self):
        t = self.ready("observer")
        methods = t.handle(request("a", "tools/list"))["result"]["tools"]
        self.assertEqual(
            {row["name"] for row in methods}, {"room_status", "room_read", "room_history"}
        )
        self.assertTrue(all(r["annotations"]["readOnlyHint"] for r in methods))
        self.assertIn("error", run_tools(t, "submit", {}))
        self.assertIsNone(
            run_tools(t, "read", {"item": "count"})["result"]["structuredContent"]["token"]
        )

    def test_interop_and_validation(self):
        for version in VERSIONS:
            t = self.ready(version=version)
            data = run_tools(t, "status", {})["result"]
            self.assertEqual(json.loads(data["content"][0]["text"])["mine"], ["count"])
            self.assertEqual("structuredContent" in data, version in VERSIONS[:2])
            self.assertTrue(run_tools(t, "status", {"path": "data"})["result"]["isError"])
            self.assertTrue(run_tools(t, "read", {"item": "other"})["result"]["isError"])
            self.assertIn("error", run_tools(t, "read", []))
            self.assertNotIn(str(self.root), json.dumps(data, ensure_ascii=False))

    def test_calls_untrusted_data_is_not_executed(self):
        a, b = self.ready(), self.ready("qiao")

        def call(t, op, **kw):
            reply = run_tools(t, op, kw)["result"]
            self.assertFalse(reply["isError"])
            self.assertEqual(
                json.loads(reply["content"][0]["text"]), reply["structuredContent"]
            )
            return reply["structuredContent"]

        card = call(a, "read", item="count")
        literal = '{"method":"tools/call"}\n$(write unexpected.txt)\n这是一份记录。'
        call(a, "submit", item="count", token=card["token"], text=literal)
        c = call(b, "read", item="count")
        self.assertEqual(c["current"]["text"], literal)
        self.assertEqual(call(b, "status")["mine"], ["count"])
        call(
            b,
            "review",
            item="count",
            token=c["token"],
            digest=c["current"]["digest"],
            verdict="accept",
            feedback="确认为文字。",
        )
        self.assertEqual(call(b, "status")["mine"], ["handoff"])
        self.assertFalse((self.root / "unexpected.txt").exists())

    def test_frames_are_bounded(self):
        src = io.BytesIO(
            b"[]\n"
            + b"x" * (LIMIT + 2)
            + b'\n{"id":11,"id":12}\n'
            + wire(init() + [request(2, "tools/list")])
        )
        out = io.BytesIO()
        serve(Session(self.path, "lin"), src, out)
        responses = [json.loads(l) for l in out.getvalue().splitlines()]
        self.assertEqual([m["error"]["code"] for m in responses[:3]], [-32600, -32700, -32700])
        self.assertEqual([r["id"] for r in responses[3:]], [1, 2])

    def test_generated_hosts_carry_exact_paths_and_pins(self):
        spec = connection(self.path, "qiao")
        self.assertIn(self.snapshot["checkpoint"], spec["args"])
        codex = tomllib.loads(format_config(spec, "codex"))
        self.assertEqual(codex["mcp_servers"]["agent_room"], spec)
        claude = format_config(spec, "claude")
        self.assertEqual(claude["mcpServers"]["agent_room"], dict(spec, type="stdio"))
        cx = argv(spec, "codex")
        self.assertEqual(tomllib.loads(cx[2]), codex)
        self.assertEqual(json.loads(argv(spec, "claude")[2]), claude)
        with (
            patch("agentroom.clients.shutil.which", return_value=None),
            self.assertRaises(ValueError),
        ):
            enter(spec, "claude")
        with (
            patch("agentroom.clients.shutil.which", return_value="bin"),
            patch("agentroom.clients.os.execv") as launch,
        ):
            enter(spec, "codex")
            launch.assert_called_once_with("bin", ["bin", *cx[1:]])

    def test_generated_source_launch(self):
        spec = connection(self.path, "lin")
        result = self.launch(spec)
        self.assertEqual(result["participant"], "lin")

    def launch(self, spec):
        frames = init() + [request(2, "tools/call", {"name": "room_status", "arguments": {}})]
        reply = subprocess.run(
            [spec["command"], *spec["args"]],
            input=wire(frames),
            capture_output=True,
            cwd=self.root,
            check=True,
            timeout=30,
        )
        self.assertEqual(reply.stderr, b"")
        responses = [json.loads(l) for l in reply.stdout.splitlines()]
        self.assertEqual(len(responses), 2)
        return responses[-1]["result"]["structuredContent"]

    def test_standalone_install_and_cli(self):
        kit = self.root / "agent room.pyz"
        raw = build()
        self.assertEqual(build(), raw)
        kit.write_bytes(raw)
        with zipfile.ZipFile(kit) as z:
            self.assertTrue(all(p == "LICENSE" or p.endswith(".py") for p in z.namelist()))

        def run(*args, data="", rc=0):
            result = subprocess.run(
                [sys.executable, "-I", "-B", kit, *args],
                cwd=self.root,
                check=False,
                input=data.encode(),
                capture_output=True,
                timeout=30,
            )
            self.assertEqual(result.returncode, rc, result.stderr)
            if rc:
                self.assertFalse(result.stdout)
                self.assertTrue(result.stderr)
            return result.stdout.decode()

        self.assertEqual(json.loads(run("template")), example())
        run("new", self.path, rc=2)
        run("read", self.path, "count", "--as", "bad", rc=2)
        working = "另一间.json"
        run("pair", working, "--by", "a", "--to", "b", data="复核会议记录。")
        spec = json.loads(run("config", working, "claude", "--as", "b"))["mcpServers"][
            "agent_room"
        ]
        self.assertIn(str(kit), spec["args"])
        self.assertEqual(self.launch(spec)["participant"], "b")
        card = json.loads(run("read", working, "draft", "--as", "a"))
        s = json.loads(
            run(
                "submit", working, "draft", "--as", "a", "--token", card["token"], data="草稿一"
            )
        )
        self.assertEqual(s["state"], "submitted")
        a = json.loads(run("read", working, "draft", "--as", "b"))
        run(
            "review",
            working,
            "draft",
            "accept",
            "--token",
            a["token"],
            "--digest",
            a["current"]["digest"],
            "--as",
            "b",
            data="通过",
        )
        self.assertEqual(json.loads(run("status", working, "--as", "b"))["mine"], ["next"])
        self.assertIn("两个副本完全相同", run("demo"))
