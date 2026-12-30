"""Exhaustive small cases. Reference uses ordered scans and substitution."""

from itertools import product

from viewgroups import groups


def reference(rows):
    clusters = []
    first = None
    for row in rows:
        for block in clusters:
            head = block[0]
            if row["signal"] == head["signal"]:
                if not first and row["action"] != head["action"]:
                    first = [head["id"], row["id"]]
                block.append(row)
                break
        else:
            clusters.append([row])
    errors = [min(sum(x["action"] != guess for x in block) for guess in (0, 1, 2))
              for block in clusters]
    return dict(groups=len(clusters), repeated=sum(len(b) > 1 for b in clusters),
                conflicts=sum(k > 0 for k in errors), minimum=sum(errors), first=first)


def check():
    tables = [[], [[]], [[None]], [[0]], [[0, None]], [[0], [None]]]
    alphabet = list(product(tables, range(3)))
    counts = []
    for length in range(5):
        n = 0
        for seq in product(alphabet, repeat=length):
            rows = [dict(id=str(i), signal=table, action=action)
                    for i, (table, action) in enumerate(seq)]
            predicted = reference(rows)
            got = groups(rows)
            if got != predicted:
                raise ValueError((rows, got, predicted))
            n += 1
        counts.append(n)
    if counts != [1, 18, 324, 5832, 104976]:
        raise ValueError(counts)
    return counts


if __name__ == "__main__":
    print("Exhaustive per length", check())
