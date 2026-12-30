"""Run a local handoff without an account, an AI service, or any existing room."""

from pathlib import Path
from tempfile import TemporaryDirectory

from corework.contract import require

from .example import example
from .storage import Session, advance, checkout, create


def demonstration():
    with TemporaryDirectory() as tmp:
        a, b = (Path(tmp) / name for name in ("one.json", "two.json"))
        create(a, example())
        timeline = ["本机演示 · 两份独立副本，两个模拟参与者，所有选择预先写定。"]

        def submit(path, actor, item, make):
            session = Session(path, actor)
            card = session.call("read", {"item": item})
            text = make(card)
            done = session.call("submit", {"item": item, "token": card["token"], "text": text})
            timeline.append(
                f"{done['events']}  {actor} 提交 {item} 第 {done['revision']} 版。{text}"
            )
            return done

        def review(path, actor, item, decision, note):
            session = Session(path, actor)
            card = session.call("read", {"item": item})
            done = session.call(
                "review",
                {
                    "item": item,
                    "token": card["token"],
                    "digest": card["current"]["digest"],
                    "verdict": decision,
                    "feedback": note,
                },
            )
            result = "接收" if decision == "accept" else "退回"
            timeline.append(f"{done['events']}  {actor} {result} {item}。{note}")
            return done

        first = submit(a, "lin", "count", lambda _: "第一箱签收 9 件，丢了 3 件。")
        checkout(a, b, first["checkpoint"])
        note = "只能确认 3 件尚待核对，不能据此说货物丢失。"
        back = review(b, "qiao", "count", "return", note)
        advance(a, b, back["checkpoint"], sender="qiao")

        def correction(card):
            require(card["recent"][-1]["feedback"] == note, "missing return")
            return "第一箱发出 12 件，已签收 9 件，余下 3 件待确认。"

        fixed = submit(a, "lin", "count", correction)
        advance(b, a, fixed["checkpoint"], sender="lin")
        review(b, "qiao", "count", "accept", "发出数与签收数分开写。")

        def summary(card):
            require(card["same_topic"][-1]["item"] == "count", "missing precedent")
            return (
                card["verified_inputs"]["count"]["text"]
                + "第二箱发出 7 件，已签收 7 件。向收货组核对第一箱。"
            )

        next_item = submit(b, "qiao", "handoff", summary)
        advance(a, b, next_item["checkpoint"], sender="qiao")
        final = review(a, "lin", "handoff", "accept", "两箱情况与下一步都写清了。")
        last = advance(b, a, final["checkpoint"], sender="lin")
        require(last["complete"] and a.read_bytes() == b.read_bytes(), "copies do not agree")
        timeline.append("两项已核对，两个副本完全相同。临时工作间随演示结束清除。")
        return "\n".join(timeline)
