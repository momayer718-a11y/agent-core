"""Construct opposite-source, identical-reading pairs for every static binary tag."""

from itertools import product

from records import read, table


def pattern(dates):
    ends = {int(t, 16) for t in dates if t != "-"}
    return "".join("1" if t in ends else "0" for t in range(3))


def trial(work):
    # These three edges were chosen after the trials, solely for a short proof.
    pairs = (("fv.hhh.", "fu.hhh."), ("vu.hhhf", "uv.hhhf"), ("vf.hhh.", "uf.hhh."))
    selected = {word for pair in pairs for word in pair}
    index = {r["word"]: r for r in read(work) if r["word"] in selected}
    edges = []
    for a, b in pairs:
        left, right = index[a], index[b]
        if left["x"] != right["y"] or left["y"] != right["x"]:
            raise ValueError("not opposing twins")
        if left["x"][3:] != left["y"][3:] or left["effect_x"][5] != "1" or right["effect_y"][5] != "2":
            raise ValueError("secondary differences or wrong intervention")
        if [j for j, value in enumerate(left["x"]) if value != "-" and int(value, 16) > j+2][0] != 5:
            raise ValueError("wrong T")
        x, y = pattern(left["x"]), pattern(left["y"])
        if x.count("1") != y.count("1") or x == y:
            raise ValueError("not a collision candidate")
        edges.append((left, right, x, y))
    for digits in product("01", repeat=6):
        code = "".join(digits)
        for left, right, x, y in edges:
            bit = code[int(x, 2)-1]
            if bit == code[int(y, 2)-1]:
                yield dict(code=code, via_x=left["row"], via_y=right["row"], T=5,
                           first_x=x, first_y=y, same_bit=bit, outside=left["x"])
                break
        else:
            raise ValueError("no collision")


def examples(data):
    return {"witnesses.csv": table(trial(data["marker_work.csv"]))}
