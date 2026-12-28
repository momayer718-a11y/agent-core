"""Read-only decision brief for local, trusted event fixtures. No write API."""

import argparse
import json
from dataclasses import asdict, dataclass, replace

from agent_core import sha
from discovery.handoff import DOMAINS, Case, ask, expected


@dataclass(frozen=True)
class Brief:
    domain: str
    work_id: str
    content_digest: str
    revision: str
    scope: str
    rules: str
    owner: str
    budget: int
    required: tuple[str, ...]
    findings: tuple[tuple[str, str, str], ...] = ()
    grant: str = ""
    attempt: str = ""
    receipt: tuple[str, str] | None = None

    def __post_init__(self):
        if not all(
            type(v) is str and v.strip()
            for v in (
                self.domain,
                self.work_id,
                self.content_digest,
                self.revision,
                self.scope,
                self.rules,
            )
        ):
            raise ValueError("missing identity")
        if (
            not self.required
            or any(not k for k in self.required)
            or len(set(self.required)) != len(self.required)
        ):
            raise ValueError("invalid contract")
        if type(self.budget) is not int or self.budget < 0:
            raise ValueError("invalid budget")
        if self.receipt is not None and not self.attempt:
            raise ValueError("receipt without attempt")

    @property
    def binding(self):
        return sha(
            [
                self.domain,
                self.work_id,
                self.content_digest,
                self.revision,
                self.scope,
                self.rules,
                self.required,
            ]
        )

    @property
    def grant_key(self):
        return sha([self.binding, self.owner, "review-only"])

    def inspect(self):
        open_items = []
        stale = []
        failed = []
        for name in self.required:
            records = [r for r in self.findings if r[0] == name]
            current = {
                result for _, binding, result in records if binding == self.binding
            }
            if not current:
                (stale if records else open_items).append(name)
            elif current != {"pass"}:
                failed.append(name)
        effect = "none"
        if self.attempt:
            effect = (
                "confirmed"
                if self.receipt == (self.attempt, self.binding)
                else "unknown"
            )
        condition = Case(
            self.domain,
            "fail" if failed else "missing" if open_items else "pass",
            not stale,
            effect,
            "current"
            if self.grant == self.grant_key
            else "expired"
            if self.grant
            else "none",
            self.budget > 0,
            bool(self.owner.strip()),
        )
        return {
            "subject": self.binding,
            "owner": self.owner,
            "missing": open_items,
            "stale": stale,
            "failed": failed,
            "action": expected(condition),
            "decision_inputs": dict(ask(condition)),
            "checks_complete": not (open_items or stale or failed),
            "write_enabled": False,
        }


def demo(domain):
    criteria = {
        "catalog": ("identity", "coverage", "quality"),
        "patch": ("build", "regression", "review"),
        "kits": ("count", "labels", "handoff"),
    }
    b = Brief(
        domain,
        "demo-1",
        sha([domain, "old"]),
        "v1",
        "group-a",
        "p1",
        "worker-a",
        4,
        criteria[domain],
    )
    signed = replace(
        b, findings=tuple((k, b.binding, "pass") for k in b.required), grant=b.grant_key
    )
    changed = replace(signed, revision="v2", content_digest=sha([domain, "new"]))
    check = replace(
        changed, findings=tuple((k, changed.binding, "pass") for k in b.required)
    )
    lost = replace(check, grant=check.grant_key, attempt="local-42")
    found = replace(lost, receipt=(lost.attempt, lost.binding))
    return [b, signed, changed, check, lost, found]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("domain", choices=DOMAINS)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    for step in demo(args.domain):
        if args.details:
            print(json.dumps({"fixture": asdict(step), "view": step.inspect()}))
        else:
            print(step.revision, step.inspect()["action"])
