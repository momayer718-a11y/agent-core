"""A single deviation and a second case whose next job is unconfirmed."""

from casebrief import render

ROWS = [
    dict(id="part.7", state="consistent", support=["prev.9", "prev.1"],
         against=[], pending=[], single=True),
    dict(id="part.2", state="ambiguous", support=["prev.4"],
         against=["prev.3"], pending=["prev.2"], single=None),
]

if __name__ == "__main__":
    print(render(ROWS))
