"""Synthetic read-only handoff. No receiver or journal is accessed."""

import json

from reconcile import reconcile


def snapshots() -> list[dict[str, str]]:
    """Show a delayed receipt and a duplicate in two cumulative snapshots."""
    first = {"id": "a", "target": "inbox", "digest": "a" * 64, "revision": 2}
    second = {"id": "b", "target": "inbox", "digest": "b" * 64, "revision": 1}
    plan = [second, first]
    early = [{**first, "origin": "left"}]
    later = [*early, {**first, "origin": "right"}, {**second, "origin": "right"}]
    return [reconcile(plan, early), reconcile(plan, later)]


if __name__ == "__main__":
    print(json.dumps(snapshots()))
