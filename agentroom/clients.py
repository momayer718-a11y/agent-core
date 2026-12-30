"""Generate explicit, session-only registration. Never edit a user's settings."""

import json
import os
import shutil
import sys
from pathlib import Path

from corework.contract import require

from .storage import Session


def launcher():
    archive = getattr(__loader__, "archive", None)
    return (
        Path(archive).absolute()
        if archive
        else Path(__file__).with_name("__main__.py").resolve()
    )


def connection(path, actor, since=None):
    session = Session(path, actor, since)
    return {
        "command": str(Path(sys.executable).absolute()),
        "args": [
            "-I",
            "-B",
            str(launcher()),
            "serve",
            str(session.path),
            "--as",
            actor,
            "--since",
            session.since,
        ],
    }


def _quote(value):
    return json.dumps(value, ensure_ascii=False)


def format_config(spec, client):
    if client == "codex":
        return "\n".join(
            ("[mcp_servers.agent_room]", *(k + " = " + _quote(v) for k, v in spec.items()))
        )
    return {"mcpServers": {"agent_room": {"type": "stdio", **spec}}}


def argv(spec, client):
    if client == "codex":
        value = "{" + ", ".join(k + " = " + _quote(v) for k, v in spec.items()) + "}"
        return ["codex", "-c", "mcp_servers.agent_room=" + value]
    return ["claude", "--mcp-config", _quote(format_config(spec, client))]


def enter(spec, client):
    args = argv(spec, client)
    program = shutil.which(args[0])
    require(program is not None, "client not installed on PATH")
    os.execv(program, [program, *args[1:]])
