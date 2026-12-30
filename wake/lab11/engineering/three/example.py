"""A handoff with mixed evidence. No previous screen is needed."""

from notices import render

ROWS = [
    dict(query="pack", state="hold", signals=["tray", "gate"],
         reason="两处信号同时出现，旧记录没有这种组合。"),
    dict(query="index", state="pass", signals=[], reason="当前组合曾在旧记录中出现。"),
    dict(query="check", state="unknown", signals=["meter"], reason="尚未收到本次读数。"),
]

if __name__ == "__main__":
    print(render(ROWS))
