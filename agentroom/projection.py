"""Fold Core records once per read, without a persistent second journal.

All paths here belong to a private temporary projection. Each submit follows an
up-to-date status read, and only its own new artifact can change between them.
The native export takes the full Workspace path and must reproduce every token.
"""

from corework.contract import require
from corework.events import History
from corework.files import hash_file
from corework.projection import observe, project


class Projection:
    def __init__(self, root):
        self.root = root

    def init(self, plan):
        start = {
            "previous": "0" * 64,
            "command": {"action": "init", "plan": plan},
            "result": {},
        }
        self.history = History([{"seq": 1, "key": "init", "event": start}])

    def status(self):
        h = self.history
        view, self.inputs = project(self.root, h)
        view["checkpoint"] = f"{h.seq}.{h.tip}"
        self.tickets = view["tickets"]
        return view

    def commit(self, key, command):
        h = self.history
        name = command["item"]
        item = h.items[name]
        action = command["action"]
        if action == "submit":
            require(self.tickets.get(name) == command["ticket"], "no current ticket")
            result = {
                "revision": item.revision + 1,
                "digest": hash_file(self.root, item.spec["artifact"]),
                "inputs": self.inputs[name],
            }
        elif action == "review":
            require(item.review is None, "already reviewed")
            result = observe(self.root, h, item)
        else:
            require(action == "invalidate", "unsupported room operation")
            result = {}
        row = {"previous": h.tip, "command": command, "result": result}
        h.apply({"seq": h.seq + 1, "key": key, "event": row})
        return result
