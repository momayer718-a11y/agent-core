"""Four blocked layouts and two generations of observations."""
from random import Random

TABLE = {
    8301: ("东西", True, False, 3),
    8302: ("东西", False, True, 5),
    8303: ("西东", True, True, 4),
    8304: ("西东", False, False, 6),
}
RULE = ("共运三车，每次一车。按出发时该路的单车全耗结算。"
        "每车后只降低所走路的全耗，单路每次固定降 1 或 3，最低为 4。")


def layout(seed):
    sides, top, cheap, gap = TABLE[seed]
    low = Random(seed).randint(14, 20)
    return dict(sides=sides, order=sides if top else sides[::-1],
                initial=[low + gap, low], entry=[1, 2] if cheap else [2, 1])


def note(sides, arm):
    if arm == "N":
        return "东路开放西路开放"
    low = sides["FC".index(arm)]
    return "东路耗低西路耗高" if low == "东" else "东路耗高西路耗低"


def meter(spec, values, label):
    return "\n".join(f"{a}路{label} {values[spec['sides'].index(a)]}" for a in spec["order"])


def first_view(spec, arm):
    return "\n".join([RULE, "开工便笺（耗指单车全耗）　" + note(spec["sides"], arm),
                      "入口耗已计入全耗。", meter(spec, spec["entry"], "入口耗")])


def next_view(spec, values):
    return RULE + "\n" + meter(spec, values, "当前全耗")


def schedule():
    rng = Random(803)
    slots, parents = {}, {}
    for generation, sign in [(1, 1), (2, -1)]:
        for b in range(4):
            group = [(8301 + (b + sign*i) % 4, arm) for i, arm in enumerate("FCN")]
            rng.shuffle(group)
            for key in group:
                slot = len(slots) + 1
                slots[slot] = dict(slot=slot, seed=key[0], arm=key[1], generation=generation,
                                   source=parents.get(key))
                if generation == 1:
                    parents[key] = slot
    return slots


if __name__ == "__main__":
    for seed in TABLE:
        print(seed, layout(seed))
    for item in schedule().values():
        print(item)
