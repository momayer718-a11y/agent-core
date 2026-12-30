"""An earlier unknown local comparison leaves the first position unresolved."""

from twoview import render

ROWS = [
    dict(id="part.7", local=True, action=True, seen=0),
    dict(id="part.2", local=None, action=False, seen=None),
    dict(id="other", local=False, action=None, seen=19),
    dict(id="tail", local=True, action=False, seen=16),
]

if __name__ == "__main__":
    print(render(ROWS))
