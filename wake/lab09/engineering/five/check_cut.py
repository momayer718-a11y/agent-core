"""Verify memory and position interventions using only the independent audit."""

from collections import Counter, defaultdict

import audit

CONTROL = ("stay", "stay_clear", "home", "home_clear", "flip")
EXTRA = ("different new_turn re_split next_diff empty_diff later_diff "
         "suffix_slower suffix_faster").split()


def verify_branch(events, k, name, text, main):
    commands, d = audit.decode(text)
    n = 2*(k+1)
    if k < 0 or k == 7:
        assert text == main
        return -1, -1, {}
    assert text[:n] == main[:n]
    if name in ("stay", "stay_clear", "flip"):
        assert text == main
    old = audit.decode(main)[1]
    memory = n if name.endswith("clear") else 0
    for side in (0, 1):
        expected = audit.choices(text[memory+side::2])
        assert expected[k+1-memory//2:] == commands[n+side::2]
    ports = audit.ports("latch", commands)
    anchor = ports[n-2:n]
    switch = {"flip": (1, 1), "home": anchor, "home_clear": anchor}.get(name, (0, 0))
    apart = []
    for index in range(k+1, 8):
        p = index*2
        left, right = ports[p] ^ switch[0], ports[p+1] ^ switch[1]
        if left != right:
            apart.append(index)
        spans = audit.slot(2, *events[index], left, right, commands[p], commands[p+1])
        assert d[p:p+2] == spans
    slower = [t for t in range(n, 16) if d[t] > old[t]]
    faster = [t for t in range(n, 16) if d[t] < old[t]]
    first = min((v//2 for v in slower+faster), default=-1)
    if name.startswith("home"):
        # Until the next simultaneous arrival the two empty histories give
        # identical durations. That first tie is costly with a shared port.
        s = next((i for i in range(k+1, 8) if events[i][0] == events[i][1]), -1)
        assert first == s
    changes = dict(different=first >= 0, new_turn=1 in commands[n:], re_split=bool(apart),
                   next_diff=first == k+1, empty_diff=first >= 0 and name == "home_clear",
                   later_diff=first > k+1, suffix_slower=len(slower), suffix_faster=len(faster))
    return first, min(apart, default=-1), changes


def trigger(original, row, events, k, group, c):
    side = int(original["who"])-1
    forced = row["forced"]
    main = original["local"]
    base = original["direct"]
    assert forced == original[("patchA", "patchB")[side]]
    cmd, spent = audit.decode(forced)
    local = audit.decode(main)[1]
    assert forced[:2*k] == main[:2*k] and cmd[2*k:2*k+2] == (0, 0)
    for s in (0, 1):
        outcomes = audit.choices(forced[s::2])
        assert outcomes[:k]+(0,)+outcomes[k+1:] == cmd[s::2]
    audit.device("latch", events, forced)
    j = 2*k+side
    key = (12*k+events[k][side],
           tuple((12*i+events[i][side], 12*i+events[i][side]+local[2*i+side]) for i in range(k)))
    group_number = int(row["key"])
    assert int(c["arrival"]) == key[0]
    assert tuple(tuple(map(int, pair.split("-"))) for pair in c["past"].split(".")) == key[1]
    assert group.setdefault(key, group_number) == group_number
    act, skip = (audit.score("latch", base, t)[0] for t in (main, forced))
    return ("turn" if local[j] < spent[j] else "direct" if local[j] > spent[j] else "tie",
            (int(act["joint"]), int(skip["joint"])), act["harmed"], skip["harmed"])


def verify_groups(stage, records, cases, total):
    mixed = wrong = loss = weight = 0
    for key_id, counts in enumerate(records):
        obs = cases[key_id]
        assert obs
        label = Counter(i[1] for i in obs)
        both = Counter(i[2] for i in obs)
        slow = [sum(x[idx] for x in obs) for idx in (3, 4)]
        left, right = label["turn"], label["direct"]
        required = dict(n=len(obs), turn_now=left, direct_now=right, tie_now=label["tie"],
                        joint_only_turn=both[1, 0], joint_only_direct=both[0, 1],
                        joint_both=both[1, 1], joint_neither=both[0, 0],
                        hurt_turn=slow[0], hurt_direct=slow[1])
        for what in ("direct", "turn"):
            required["first_case_"+what] = min((r[0] for r in obs if r[1] == what), default=-1)
        assert all(int(counts[k]) == n for k, n in required.items())
        assert int(counts["key"]) == key_id
        if left and right:
            mixed += 1
            weight += len(obs)
        wrong += min(left, right)
        loss += min(both[1, 0], both[0, 1])
    r = next(r for r in audit.read("ambiguity") if r["stage"] == stage)
    assert [int(x) for k, x in r.items() if k != "stage"] == [
        total, len(records), sum(map(len, cases.values())), mixed, weight, wrong, loss]


def run():
    if not __debug__:
        raise RuntimeError("keep assertions enabled")
    all_keys = audit.read("keys")
    scores = {(x["stage"], x["scope"], x["branch"]): x for x in audit.read("cut_scores")}
    for stage in ("dev", "test"):
        local = audit.read(stage+"_latch")
        cuts = audit.read(stage+"_cut")
        keys = [k for k in all_keys if k["stage"] == stage]
        counts = defaultdict(Counter)
        group, events = {}, defaultdict(list)
        for (i, _, pairs), old, row in zip(audit.arrivals(stage), local, cuts, strict=True):
            assert int(old["case"]) == i == int(row["case"])
            k = int(old["turn"])
            assert k == int(row["turn"])
            for name in CONTROL:
                first, apart, new = verify_branch(pairs, k, name, row[name], old["local"])
                assert first == int(row[name+"_diff"]) and apart == int(row[name+"_apart"])
                cost = audit.score("latch", old["direct"], row[name])[0]
                for scope in (("all", "tail") if 0 <= k < 7 else ("all",)):
                    counts[scope, name].update(cost)
                    counts[scope, name].update(new)
            key_id = int(row["key"])
            if k >= 0:
                result = trigger(old, row, pairs, k, group, keys[key_id])
                events[key_id].append((i, *result))
            else:
                assert key_id == -1 and not row["forced"]
        assert len(group) == len(keys)
        verify_groups(stage, keys, events, len(local))
        for (scope, name), totals in counts.items():
            expected = {f: str(totals[f]) for f in audit.SCORE+EXTRA}
            assert scores.pop((stage, scope, name)) == dict(
                expected, stage=stage, scope=scope, branch=name)
    assert not scores


if __name__ == "__main__":
    run()
    print("all positions, memories, alternate decisions and exact history keys checked")
