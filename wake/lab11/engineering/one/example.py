"""A single interrupted delivery. No external state is needed."""

from presentation import render

if __name__ == "__main__":
    rows = [{"id": "proof", "title": "核对收件", "state": "unknown",
             "depends": [], "reason": "原交付未收到回执"}]
    summary = {"complete": False, "next": [], "hold": ["proof"], "reusable": [], "review": []}
    print(render(rows, summary))
