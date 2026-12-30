"""Both totals drop. One slower job and a tail increase still matter."""

from pairview import render

ROWS = [
    dict(side="west", before=14, after=12, tail_delta=1, late_delta=1, slower=["w.2"]),
    dict(side="east", before=12, after=9, tail_delta=-2, late_delta=0, slower=[]),
]

if __name__ == "__main__":
    print(render(ROWS))
