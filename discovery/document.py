"""Local smoke check on a returned document. No network calls or publishing."""

import argparse
import json
from dataclasses import replace
from pathlib import Path

from agent_core import sha
from discovery.brief import Brief


def check(snapshot, requirements):
    """Requirements are written by the operator, not extracted from untrusted body."""
    if not requirements or any(
        type(v) is not list or not v or not all(type(t) is str and t.strip() for t in v)
        for v in requirements.values()
    ):
        raise ValueError("empty check")
    text = snapshot["content"]
    if (
        not isinstance(text, str)
        or not text
        or not snapshot["document_id"]
        or not snapshot["revision_id"]
    ):
        raise ValueError("missing document identity or content")
    b = Brief(
        "document",
        sha(snapshot["document_id"]),
        sha(text),
        str(snapshot["revision_id"]),
        "text-and-anchors",
        sha(requirements),
        "author",
        1,
        tuple(requirements),
    )
    facts = tuple(
        (key, b.binding, "pass" if all(s in text for s in terms) else "fail")
        for key, terms in requirements.items()
    )
    return replace(b, findings=facts)


def review(brief):
    """Only the presence of anchors can be established from this input."""
    if brief.domain != "document" or brief.scope != "text-and-anchors":
        raise ValueError("not a document presence check")
    v = brief.inspect()
    return {
        "subject": v["subject"],
        "failed_anchors": v["failed"],
        "stale_anchors": v["stale"],
        "missing_anchors": v["missing"],
        "anchor_check_complete": v["checks_complete"],
        "meaning": "unverified",
        "next": "independent_content_review" if v["checks_complete"] else v["action"],
        "accepted": False,
        "write_enabled": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("requirements", type=Path)
    args = parser.parse_args()
    snapshot = json.loads(args.snapshot.read_text())["data"]["document"]
    b = check(snapshot, json.loads(args.requirements.read_text()))
    print(json.dumps(review(b), ensure_ascii=False, indent=2))
