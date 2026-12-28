"""Cases where a single closed-projection deduction might undercount."""
from itertools import product
from bench import emit
from weave import compile_job, forecast, profile, weave


def cases():
    for j, e, p in product(range(4, 7), range(-1, 3), (1, 2)):
        job = [[2]*n for n in (1, j, 2*j+5+e)]
        raw, shallow, prediction = forecast(job, p)
        word = weave(job, p)
        losses = profile(job, p, word)
        if not losses:
            compile_job(job, p)
        yield dict(job=job, p=p, raw=raw, shallow=shallow, prediction=prediction,
                   word="".join(map(str, word)), repeat=losses)


if __name__ == "__main__":
    emit(cases())
