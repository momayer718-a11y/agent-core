"""Receiver observations under a trusted, single-host plan.

Admit only the named, ticket-bound blocks in the local journal. A completed
file alone does not establish membership. A membership record alone does not
establish that a block still exists. An independent seal declares the scope.
"""

import os
import stat
from pathlib import Path

from .blocks import install
from .contract import (
    RECEIPTS,
    canonical,
    digest,
    fields,
    fingerprint,
    identifier,
    positive,
    require,
)
from .effects import assess
from .files import MAX_JSON, decode, hash_file
from .ranges import gaps


def directory(name, revision):
    return f"{RECEIPTS}/{identifier(name)}/{positive(revision)}"


def part(
    workspace, ticket, origin, name, revision, target, source, position, effect, received_file
):
    """Describe one observation, hashing the receiver's own bytes."""
    path = Path(received_file)
    return {
        "kind": "row",
        "workspace": identifier(workspace),
        "ticket": digest(ticket),
        "origin": identifier(origin),
        "source": identifier(source),
        "position": _position(position),
        "record": {
            "id": identifier(name),
            "revision": positive(revision),
            "target": identifier(target),
            "effect": identifier(effect),
            "digest": hash_file(path.parent.resolve(), path.name),
        },
    }


def seal(workspace, ticket, origin, totals):
    """Transcribe totals from the receiver's closed register, never infer them here."""
    gaps(totals, [])
    return {
        "kind": "seal",
        "workspace": identifier(workspace),
        "ticket": digest(ticket),
        "origin": identifier(origin),
        "totals": totals,
    }


def _position(value):
    require(positive(value) < 2**63, "invalid evidence position")
    return value


def compact(plan, packet):
    """Retain an index, not a replacement for the received block."""
    require(plan["version"] == 2, "segmented evidence requires a version 2 plan")
    require(type(packet) is dict, "missing evidence packet")
    base = ("kind", "workspace", "ticket", "origin")
    if packet.get("kind") == "seal":
        fields(packet, *base, "totals")
        entry = {"kind": "seal", "totals": packet["totals"]}
    else:
        fields(packet, *base, "source", "position", "record")
        require(packet["kind"] == "row", "unknown packet type")
        record = packet["record"]
        fields(record, "id", "revision", "digest", "target", "effect")
        require(len(canonical(packet)) <= MAX_JSON, "evidence packet too large")
        entry = {
            "kind": "row",
            "source": packet["source"],
            "position": packet["position"],
            "block": fingerprint(packet),
        }
    require(
        packet["workspace"] == plan["id"] and packet["origin"] == plan["receiver"],
        "wrong workspace or receiver",
    )
    return {**entry, "ticket": digest(packet["ticket"])}


def check_entry(plan, item, entry):
    require(plan["version"] == 2 and item.submission, "no segmented submission")
    require(type(entry) is dict, "missing entry")
    if entry.get("kind") == "seal":
        fields(entry, "kind", "ticket", "totals")
        gaps(entry["totals"], [])
        require(
            entry["totals"].keys() == set(item.spec["sources"]),
            "seal must cover the planned sources exactly",
        )
    else:
        fields(entry, "kind", "ticket", "source", "position", "block")
        require(
            entry["kind"] == "row" and identifier(entry["source"]) in item.spec["sources"],
            "unknown source",
        )
        _position(entry["position"])
        digest(entry["block"])
    require(
        digest(entry["ticket"]) == fingerprint(item.submission["scope"]),
        "wrong submission ticket",
    )


def _expected(item):
    return {
        "id": item.spec["id"],
        "target": item.spec["target"],
        "revision": item.revision,
        "digest": item.submission["digest"],
    }


def _receipt(item, packet):
    row = {**packet["record"], "source": packet["source"]}
    result = assess(_expected(item), [row])
    return row, {"matches": result["state"] == "verified", "effect": row["effect"]}


def save(root, item, packet, entry):
    """A crash before journal append can leave an inert, content-addressed file."""
    if entry["kind"] == "seal":
        return {}
    _, result = _receipt(item, packet)
    parent = Path(root)
    for component in directory(item.spec["id"], item.revision).split("/"):
        child = parent / component
        try:
            child.mkdir(mode=0o700)
        except FileExistsError:
            pass
        require(stat.S_ISDIR(child.lstat().st_mode), "unsafe receipt directory")
        # Cooperating writers may have created the name just before our mkdir.
        fd = os.open(parent, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        parent = child
    install(parent / (entry["block"] + ".json"), canonical(packet))
    return result


def remember(item, entry, result):
    if entry["kind"] == "seal":
        fields(result)
        if item.totals is None:
            item.totals = entry["totals"]
            if any(n > item.totals[s] for s, n in item.positions):
                item.dispute = True
        elif item.totals != entry["totals"]:
            item.dispute = True
        return
    fields(result, "matches", "effect")
    require(type(result["matches"]) is bool, "invalid effect match")
    effect = identifier(result["effect"])
    block = entry["block"]
    require(
        block not in item.blocks or item.blocks[block] == (entry, result),
        "different observations of the same block",
    )
    slot = (entry["source"], entry["position"])
    stored = item.positions.setdefault(slot, block)
    if (
        not result["matches"]
        or stored != block
        or (item.effect is not None and item.effect != effect)
        or (item.totals is not None and entry["position"] > item.totals[entry["source"]])
    ):
        item.dispute = True
    item.blocks[block] = (entry, result)
    item.effect = effect


def _read(root, base, block):
    # A killed hard-link publisher may leave an extra staging name. Accept it
    # only if every extra link is a publisher temporary in this very directory.
    from .files import _file

    with _file(root, f"{base}/{block}.json", stage_pattern=r"\.pending-[a-f0-9]{32}") as f:
        raw = f.read(MAX_JSON + 1)
    packet = decode(raw)
    require(
        canonical(packet) == raw and fingerprint(packet) == block, "evidence content changed"
    )
    return packet


def snapshot(root, plan, item):
    """Inspect only authorized, indexed evidence. Never expand an integer range."""
    base = directory(item.spec["id"], item.revision)
    seen, rows, found = [], [], []
    bad = item.dispute
    for block, (entry, result) in item.blocks.items():
        try:
            packet = _read(root, base, block)
            require(compact(plan, packet) == entry, "receipt index mismatch")
            row, facts = _receipt(item, packet)
            require(facts == result, "receipt facts changed")
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            bad = True
            continue
        rows.append(row)
        seen.append({"source": entry["source"], "position": entry["position"]})
        found.append(block)
    totals = item.totals
    missing = {}
    if totals is not None:
        # The index remembers a committed excess even after its block disappears.
        inside = [r for r in seen if r["position"] <= totals[r["source"]]]
        missing = {s: spans for s, spans in gaps(totals, inside).items() if spans}
    verdict = assess(_expected(item), rows)
    if item.overlaps:
        state = "conflict"
        why = "同一实际效果编号被多张交付票据占用，须由接收方核对归属，禁止重发"
    elif bad or verdict["state"] == "conflict":
        state = "conflict"
        why = "接收记录冲突、超出范围或不可安全读取，禁止重发"
    elif totals is None:
        state = "unknown"
        why = "缺接收方的独立结束清单，不能从现有记录推断总数"
    elif missing:
        state = "unknown"
        why = "缺少接收记录，只读补查原交付，禁止重发"
    elif verdict["state"] != "verified":
        state = "unknown"
        why = "来源都已结束，但没有实际效果记录，禁止重发"
    else:
        state = "verified"
        why = "范围齐全，接收方的效果编号唯一且与交付相符"
    evidence = (
        fingerprint({"totals": totals, "blocks": sorted(found)})
        if totals is not None or found
        else None
    )
    return {"revision": item.revision, "state": state, "evidence": evidence}, {
        "sealed": totals is not None,
        "totals": totals,
        "present": len(rows),
        "indexed": len(item.blocks),
        "effects": verdict["effects"],
        "overlaps": {
            effect: [{"id": name, "revision": rev} for name, rev in sorted(tickets)]
            for effect, tickets in sorted(item.overlaps.items())
        },
        "missing": missing,
        "reason": why,
        "state": state,
    }
