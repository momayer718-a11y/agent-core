"""Check all ordered comparisons against finite sets of occupied job ticks."""

from itertools import permutations, product


def expected(jobs, costs):
    occupied = {name: {(job, tick) for job, value in zip(jobs, times)
                       for tick in range(value)}
                for name, times in costs.items()}
    keep = [key for key, use in occupied.items() if not any(x < use for x in occupied.values())]

    def freed(before, after):
        changed = {j for j, _ in occupied[before]-occupied[after]}
        return [j for j in jobs if j in changed]

    return dict(front=keep, pairs=[dict(base=a, trial=b, faster=freed(a, b), slower=freed(b, a))
                                  for a, b in permutations(costs, 2)])


def check(front):
    count = 0
    for j in range(1, 5):
        jobs = list("z3Aw"[:j])
        steps, limit = (2, 4) if j == 4 else (3, 3)
        options = list(product(range(steps), repeat=j))
        for m in range(limit+1):
            for example in product(options, repeat=m):
                costs = dict(zip("A3zw"[:m], example))
                answer = expected(jobs, costs)
                rows = [dict(id=k, costs=list(seq)) for k, seq in costs.items()]
                if front(jobs, rows) != answer:
                    raise ArithmeticError((jobs, costs))
                count += 1
    if count != 91205:
        raise ArithmeticError("incomplete enumeration")
    return count


if __name__ == "__main__":
    from waitfront import front
    print("Matched", check(front), "matrices")
