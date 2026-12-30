"""A delayed audit receipt and a separate case of genuinely unavailable feedback."""

from pathlib import Path
from tempfile import TemporaryDirectory

from .contrast import ARMS, KINDS, describe
from .contrastbook import extend_contrast, inspect_contrast, open_contrast
from .guard import advice


def example(*, unheard=False):
    """Two queues. Our fourth arrival is early; only the fifth wait differs."""
    order = {side: [f"{side}{i}" for i in range(1, 6)] for side in ("A", "B")}
    events = []
    for arm in ARMS:
        for i, (a, b) in enumerate(
            zip((4, 16, 28, 39, 52), (4, 16, 28, 40, 52), strict=True), 1
        ):
            if arm == "right" and i >= 4:
                b += 5
            w = 0 if arm == "right" and i == 5 else 2
            done = a + w + 2 + (arm == "left" and i == 4)
            notice = 55 if unheard and i == 4 else done
            for side, row in (
                ("A", [a, w, a + w, done, notice]),
                ("B", [b, 0, b, b + 2, b + 2]),
            ):
                for k, v in zip(KINDS, row, strict=True):
                    seen = row[0] if k == "wait" else v
                    if side == "A" and i == 4 and k == "known" and arm == "right":
                        seen = 65
                    events.append(
                        {"id": side + str(i), "arm": arm, "kind": k, "value": v, "seen": seen}
                    )
    return {"order": order, "events": sorted(events, key=lambda e: e["seen"])}


def demo(part=None, *, unheard=False):
    case = example(unheard=unheard)
    manifest = {"order": case["order"]}
    early = [e for e in case["events"] if e["seen"] < 65]
    late = case["events"][len(early) :]
    if part in ("case", "manifest", "first", "late"):
        return {"case": case, "manifest": manifest, "first": early, "late": late}[part]
    with TemporaryDirectory() as d:
        book = Path(d) / "timeline"
        pin = open_contrast(book, manifest)["checkpoint"]
        cut = extend_contrast(book, pin, early, 65)["checkpoint"]
        final = extend_contrast(book, cut, late, 66)["checkpoint"]
        old = inspect_contrast(book, check=cut, cut=65, focus="A5")["view"]
        new = inspect_contrast(book, check=final, focus="A5")["view"]
    if part == "json":
        return advice(earlier=old, later=new)
    p = old["sides"]["A"]
    action = p["action"]["id"]
    return (
        f"第一次复核，截止第 65 拍前，行动已在 {action} 分开，尚缺右侧 A4 的获知凭据。\n"
        "第 65 拍收到这张凭据。以下按原决定时刻重建。\n" + describe(new)
    )
