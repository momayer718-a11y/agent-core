"""Only these three rows and the public module are needed."""

from briefing import render_recovery

if __name__ == "__main__":
    rows = [
        dict(id="wrap", title="归档", state="todo", roots=["box"], missing={}, reason=""),
        dict(id="box", title="核对收件", state="unknown", roots=["box"],
             missing={"east": [[2, 3], [7, 7]]}, reason="回执缺页"),
        dict(id="notes", title="整理说明", state="todo", roots=["notes"], missing={}, reason=""),
    ]
    print(render_recovery(rows))
