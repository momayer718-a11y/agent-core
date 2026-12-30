"""Read the same ticket at four points. Never send or retry anything."""

from effects import assess


def snapshots():
    expected = dict(id="item", target="tray", digest="a" * 64, revision=2)
    first = dict(expected, source="left", effect="r1")
    reread = dict(first, source="right")
    return {
        "empty": assess(expected, []),
        "one_seen_twice": assess(expected, [first, reread]),
        "another_effect": assess(expected, [first, reread, dict(first, effect="r2")]),
        "wrong_target_same_effect": assess(expected, [first, dict(reread, target="shelf")]),
    }


if __name__ == "__main__":
    for case, decision in snapshots().items():
        print(case, decision)
