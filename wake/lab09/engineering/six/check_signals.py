"""Independent arithmetic check using binary advances and collision sets."""

from collections import Counter, defaultdict
import audit


def run(stage):
    days, _ = audit.schedules(stage)
    common = audit.read(stage+"_shared")
    split = audit.read(stage+"_split")
    pairs, twins = audit.read(stage+"_signals"), audit.read(stage+"_shadow")
    counts, observed = defaultdict(Counter), defaultdict(lambda: defaultdict(list))
    for row, x, y, pair, twin in zip(days, common, split, pairs, twins, strict=True):
        w, p = audit.ordered(row)
        assert row["case"] == pair["case"] == twin["split_case"]
        assert int(twin["moments"]) == len(w)
        other = days[int(twin["shared_twin"])]
        assert audit.ordered(other) == (w, w)
        assert common[int(other["case"])]["keep"] == y["keep"]
        flags = "".join("1" if a > b else "0" for a, b in zip(w, p, strict=True))
        collision = [5+i for i, e in enumerate(flags) if e == "1"]
        limit = len(w)+4
        hint = audit.initial(collision)
        assert int(pair["keep_return"]) == hint
        assert int(pair["keep_visible"]) == (hint+1 if 0 <= hint < limit else -1)
        for q, method in (("1", "one"), ("2", "two")):
            a, b = int(x["stop"+q]), int(y["stop"+q])
            assert twin["stop"+q] == y["stop"+q]
            assert b == -1 or a < 0 or a >= b
            possible = 0 <= hint < limit
            prior = possible and (b == -1 or hint < b)
            identical = b >= 0 and not [k for k in collision if k < b]
            # A first release without a prior signal happens just after
            # coincident advances. Since all periods exceed one, both are normal.
            if identical:
                assert a == b and w[a-5] == p[a-5] == "0"
                assert int(x["first_return"+q]) == b
            assert [int(pair[key+q]) for key in ("first", "prior", "induced", "equal")] == [
                b, int(prior), int(identical), int(identical)]
            for group in ("all", x["group"]):
                counts[method, group].update(
                    runs=1, no_early=int(w, 2) == 0, exposed=bool(collision),
                    no_difference=not collision, last_only=hint == limit,
                    usable=possible, before_stop=prior, after_stop=possible and not prior,
                    active_only=identical, active_late=int(x["first_return"+q]) == limit,
                    stopped_shared=a >= 0, stopped_split=b >= 0, identical_at_stop=identical,
                    earlier_joint_loss=a >= 0 and not identical, survived=b >= 0 and a < 0)
        # A local history along uninterrupted waiting is determined by the
        # advance prefix through now, and the collision prefix strictly before.
        for j in range(len(w)):
            both = w[j] == p[j]
            for group in ("all", x["group"]):
                observed[group][w[:j+1], flags[:j]].append(1 if both else 2)
                observed[group][w[:j+1], "0"*j].append(3)
    audit.verify_table(stage+"_exposure", "method group", counts)
    tables = defaultdict(Counter)
    for group, groups in observed.items():
        for values in groups.values():
            released, total = values.count(3), len(values)
            bad = values.count(1)
            tables[group,].update(runs=1, moments=total, split_keys=released > 0,
                                  ambiguous_keys=0 < released < total,
                                  certain_split_keys=total == released,
                                  mixed_now=0 < bad < total, split_moments=released,
                                  unsafe_at_same_history=released*int(bad > 0),
                                  min_wrong=min(bad, total-bad))
    audit.verify_table(stage+"_keys", "group", tables)
    assert tables["all",]["certain_split_keys"] == 0
    assert tables["all",]["unsafe_at_same_history"] == len(days)*len(w)
