"""Small standalone example. Source judgments come from the caller."""

from sourceview import render

ROWS = [
    dict(id="take.1", state="incomplete", sources=["east"], reason="西线的返还记录尚未收齐。"),
    dict(id="take.2", state="multiple", sources=["west", "east"], reason="两种分配都满足延迟范围。"),
    dict(id="batch", state="unique", sources=["east"], reason="假设整批走同一条线，只有东线相容。"),
    dict(id="retry", state="conflict", sources=[], reason="两次取用只能配到同一次返还。"),
    dict(id="idle", state="empty", sources=[], reason="此时段尚无取用。"),
]

if __name__ == "__main__":
    print(render(ROWS))
