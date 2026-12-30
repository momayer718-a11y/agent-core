"""Independent ordered pair differences and exhaustive small matrices."""

from itertools import product

from waitspread import regrets


def oracle(actions, rows):
    scores = []
    if not rows:
        return {"scores": [], "best": []}
    for i, name in enumerate(actions):
        delta = [(row["id"], row["costs"][i]-cost)
                 for row in rows for cost in row["costs"]]
        limit = max(v for _, v in delta)
        witnesses = list(dict.fromkeys(k for k, v in delta if v == limit))
        scores.append({"id": name, "worst": limit, "where": witnesses})
    choices = [q["id"] for q in scores if all(q["worst"] <= r["worst"] for r in scores)]
    return {"scores": scores, "best": choices}


def check():
    counts = []
    for width in range(1, 4):
        ids = ["x", "A", "7"][:width]
        checked = 0
        for height in range(4):
            for block in product(range(3), repeat=width*height):
                rows = [dict(id=name, costs=list(block[j*width:j*width+width]))
                        for j, name in enumerate(["7", "B", "x"][:height])]
                expected = oracle(ids, rows)
                if regrets(ids, rows) != expected:
                    raise ValueError((width, height, block))
                shifted = [dict(id=row["id"], costs=[q+(2**63-3-j) for q in row["costs"]])
                           for j, row in enumerate(rows)]
                if regrets(ids, shifted) != expected:
                    raise ValueError("row offset")
                permuted = [dict(id=r["id"], costs=r["costs"][::-1]) for r in rows[::-1]]
                reverse = {"best": expected["best"][::-1], "scores": [
                    dict(item, where=item["where"][::-1]) for item in expected["scores"][::-1]]}
                if regrets(ids[::-1], permuted) != reverse:
                    raise ValueError("reverse order")
                checked += 1
        counts.append(checked)
    return counts


if __name__ == "__main__":
    print(check())
