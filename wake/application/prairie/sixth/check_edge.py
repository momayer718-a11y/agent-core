from check_many import bounds, inspect_word, optimum, records, track


def audit_edge():
    expected = {(j, 2*j+k, p) for j in (4, 5, 6) for k in (4, 5, 6, 7) for p in (1, 2)}
    used = bad = fp = passes = 0
    for r in records("edge.jsonl"):
        job, p = r["job"], r["p"]
        x, j, t = map(len, job)
        assert x == 1 and all(n == 2 for g in job for n in g)
        expected.remove((j, t, p))
        paths = [track(job[0]), track(job[1]), track(job[2], p)]
        loss, states = optimum(paths, 4_000_000-used)
        used += states
        assert inspect_word(paths, r) == loss == r["prediction"] == max(0, t-5-2*j)
        assert bounds(job, p) == (r["raw"], r["shallow"])
        bad += r["shallow"] != loss
        fp += loss > 0 and r["shallow"] == 0
        passes += not loss
    assert not expected
    print("edge", used, "states", passes, "passes", bad, "shallow misses", fp, "false accepts")


if __name__ == "__main__":
    assert __debug__
    audit_edge()
