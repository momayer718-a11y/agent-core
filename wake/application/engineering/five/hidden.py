"""Post hoc audit. Read existing trials; never call the workplace or the policies."""

from collections import Counter, defaultdict

from grading import jobs, times


def audit(entry, label):
    case, arm = entry["case"], entry["arms"][label]
    work = jobs(case)
    stamp = times(work, arm)
    fixed, hidden = [0, 0], []
    n = len(case[1])
    for k in range(n):
        if case[1][k] != case[2][k]:
            continue
        if arm[2][k] == ".":
            hidden.append(k)
        else:
            fixed[int(arm[2][k])] += 1
    elapsed = [[stamp[key][2]-work[key][1] for key in work if key[0] == side] for side in "AB"]
    required = [(sum(row)-n)//2+1 for row in elapsed]
    support = [q-c for q, c in zip(required, fixed)]
    acceptable_tail = max(map(max, elapsed)) <= 3
    compatible = acceptable_tail and sum(max(0, v) for v in support) <= len(hidden)
    guaranteed = acceptable_tail and max(support) <= 0

    # Only after computing what the trial alone can certify, read the true reference.
    true_losses = [entry["arms"]["now"][2].count(str(i)) for i in (0, 1)]
    observed = acceptable_tail and all(a >= b for a, b in zip(true_losses, required))
    proof = [max(0, v) for v in support] if observed else None
    return dict(hidden=hidden, possible=compatible, certain=guaranteed, joint=observed, facts=proof)


def inspect(data):
    final = {}
    for label in ("recent", "contrast"):
        rows = []
        groups = defaultdict(list)
        sizes = Counter()
        for i, rec in enumerate(data):
            view = (*rec["case"][1:3], *rec["arms"][label])
            groups[view].append(i)
            rows.append(audit(rec, label))
            if rows[-1]["joint"]:
                sizes[str(sum(rows[-1]["facts"]))] += 1
        mixed = [v for v in groups.values() if len({rows[i]["joint"] for i in v}) == 2]
        count = dict(groups=len(groups), mixed=len(mixed), mixed_cases=sum(map(len, mixed)),
                     mixed_joint=sum(rows[i]["joint"] for v in mixed for i in v),
                     possible=sum(row["possible"] for row in rows), certain=sum(row["certain"] for row in rows),
                     proof_sizes=sizes, observed=sum(sizes.values()))
        final[label] = dict(totals=count, conflicts=mixed, cases=rows)
    return final
