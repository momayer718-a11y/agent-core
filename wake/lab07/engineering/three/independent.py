"""Reconstruct receipts from public case indices. No study code is imported."""

from collections import deque
from hashlib import sha256
from itertools import combinations, permutations
import json
from pathlib import Path
from struct import Struct

HERE = Path(__file__).resolve().parent


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def records(name):
    parts = sorted(HERE.glob(name + "_*.jsonl"))
    check(bool(parts), "missing records")
    for path in parts:
        with path.open("rb") as stream:
            for line in stream:
                yield json.loads(line)


def route_map(edges, directed, size, mode, failed, reverse):
    # Breadth-first search with a stable tie order, rather than listing paths.
    steps = [[] for _ in range(size)]
    for i in sorted(range(len(edges)), reverse=bool(mode)):
        slot = len(edges) - 1 - i if reverse else i
        if slot == failed:
            continue
        a, b = edges[i]
        steps[a].append((b, 1 << slot))
        if not directed:
            steps[b].append((a, 1 << slot))
    results = {}
    for source in range(size):
        queue = deque([source])
        known = {source: 0}
        while queue:
            a = queue.popleft()
            for b, marker in steps[a]:
                if b not in known:
                    known[b] = known[a] | marker
                    queue.append(b)
        for dest, trace in known.items():
            results[source, dest] = trace
    return results


def catalog(record, name, number):
    n, m = len(record["queries"]), len(record["resources"])
    relabeled = n in (20, 30)
    if name == "workshop":
        tasks = list(combinations(range(4), 2)) + list(combinations(range(4), 3))
        check(n == 10 and record["resources"] == [f"r{i}" for i in range(4)], "tool dimensions")
    else:
        directed = name != "undirected"
        size = {6: 4, 12: 4, 20: 5, 30: 6}[n]
        pairs = list((permutations if directed else combinations)(range(size), 2))
        if directed:
            forward = [(i, (i + 1) % size) for i in range(size)]
            index = number if size < 6 else 63 ^ (1 << (5 - number))
            edges = forward + [(b, a) for i, (a, b) in enumerate(forward) if (index >> i) & 1]
        else:
            edges = [tuple(map(int, label[1:])) for label in record["resources"]]
            check(edges == sorted(set(edges)) and all(a < b for a, b in edges), "undirected structure")
        tasks = [pairs[(7 * i + 3) % n] for i in range(n)] if relabeled else pairs
        check(len(edges) == m and len(tasks) == n, "route dimensions")
        resource_ids = [f"k{i:02}" for i in range(m)] if relabeled else [f"r{a}{b}" for a, b in edges]
        check(record["resources"] == resource_ids, "resource names")
    names = ([f"q{i:02}" for i in range(n)] if relabeled else
             ["j" + "".join(map(str, task)) for task in tasks])
    check(record["queries"] == names, "request names")

    table = {}
    for failed in range(-1, m):
        row = []
        for mode in (0, 1):
            if name != "workshop":
                routes = route_map(edges, directed, size, mode, failed, relabeled)
            for job in tasks:
                if name == "workshop":
                    good = sorted(set(job) - {failed}, reverse=bool(mode))
                    marks = sum(1 << i for i in good[:2]) if len(good) >= 2 else 0
                else:
                    marks = routes.get(job, 0)
                row.append(marks)
        table[failed] = row

    def camera(row, old):
        visible = []
        for j, marks in enumerate(row):
            mode, q = divmod(j, n)
            if marks and name in ("alias", "repair", "separate"):
                ghost = (3 * q + mode + 1) % m
                marks |= 1 << (ghost + (m if name == "separate" else 0))
            if marks and name in ("drift6", "steady6"):
                shift = int(name == "drift6" and not old)
                marks |= 1 << ((5 * q + 2 * mode + 3 + shift) % m)
            visible.append(marks)
        return visible

    old = camera(table[-1], True)
    check(all(old) and record["old"] == [1] * n, "frozen answers")
    check(record["history"] == [[j % n, j // n, 1, marks] for j, marks in enumerate(old)],
          "old marks")
    return old, {f: camera(row, False) for f, row in table.items()}


def expected_notice(state, old, n, fields):
    lost, live, served, ever, post, fresh, whole, arrivals, completed = state
    def matches(bits, either=False):
        if bits <= 0:
            return 0
        result = 0
        for q in range(n):
            marks = old[q] | old[q + n] if either else old[q] & old[q + n]
            if marks & bits:
                result |= 1 << q
        return result
    if fields == 5:
        return [lost, whole, live, fresh, arrivals, matches(lost & ~live) & ~served,
                matches(lost & ~fresh) & ~served, matches(whole) & ~completed,
                matches(whole & ~arrivals) & ~completed]
    simple = [matches(lost, True), matches(lost), post]
    if fields == 1:
        return [lost] + simple
    reduced = matches(lost & ~live)
    return [lost, live, served, ever] + simple + [reduced, reduced & ~served, matches(lost & ~ever)]


def rebuild(old, visible, questions, codes, changes, fields, memo):
    n = len(old) // 2
    cursor = code = 0
    active = served = seen = post = fresh = arrivals = completed = 0
    lost = whole = -1
    indices = []
    for t in range(len(visible) + 1):
        if cursor < len(changes) and changes[cursor] == t + 1:
            code = changes[cursor + 1]
            cursor += 2
        state = lost, active, served, seen, post, fresh, whole, arrivals, completed
        if state not in memo:
            memo[state] = expected_notice(state, old, n, fields)
        if memo[state] != codes[code]:
            raise AssertionError(("non-prefix decision", t, memo[state], codes[code]))
        indices.append(code)
        if t == len(visible):
            break
        j, current = questions[t], visible[t]
        bit = 1 << (j % n)
        if not current:
            post |= bit
            continue
        seen |= current
        if old[j] != current:
            whole &= old[j]
        absent = old[j] ^ (old[j] & current)
        if absent:
            lost &= absent
        introduced = current ^ (old[j] & current)
        if lost >= 0:
            active |= current
            fresh |= introduced
            served |= bit
        if whole >= 0:
            arrivals |= introduced
            completed |= bit
    check(cursor == len(changes), "invalid change time")
    return indices


def blank():
    return dict(runs=0, right=0, wrong=0, pending=0, unanswered=0, indistinguishable=0,
                primary=dict(early=0, onsite=0, after=0, never=0, withdrawn=0, full_early=0,
                             retained=0, false_stops=0, saved=0, residual=0, withheld=0,
                             held_pending=0, lead={}, scope_numerator=0, quota_numerator=0))


def rescore(primary, item, number, result, extra, comparisons, scope_hash, samples, name, normal_stops):
    old, table = catalog(item, name, number)
    n, m = len(item["queries"]), len(item["resources"])
    length, stride = 2 * n, 2 * m + 1
    check(len(item["changes"]) == 4 * n * stride, "track count")
    f, methods = len(item["fields"]), item["methods"]
    check(f in (1, 4, 5) and len(set(methods)) == len(methods), "method header")
    col = f + methods.index(primary)
    codes = item["codes"]
    if "packet" in methods:
        check(all(row[-1] == row[-2] for row in codes), "ineffective subtraction")
    packer = Struct(">" + "I" * len(methods))
    packed = [packer.pack(*r[f:]) for r in codes]
    memo = {}
    for case, updates in enumerate(item["changes"]):
        order, variant = divmod(case, stride)
        if not variant:
            offset, local = divmod(order, 4)
            step, mode = (1, -1)[local // 2], local % 2
            questions = [(offset + step * i) % n + ((mode + i // n) % 2) * n for i in range(length)]
            target_bits = [1 << (q % n) for q in questions]
            twin = [table[-1][q] for q in questions]
            visible = twin
        else:
            failure = (variant - 1) // 2
            since = n // 2 if not variant % 2 else 0
            visible = twin[:since] + [table[failure][q] for q in questions[since:]]

        seq = rebuild(old, visible, questions, codes, updates, f, memo)
        scope_hash.update(b"".join(packed[c] for c in seq))
        flags = [codes[c][col] for c in seq]
        if not variant:
            healthy_flags, healthy_seq = flags, seq
        errors = visible.count(0)
        group = "error" if errors else ("quiet" if variant else "normal")
        summary = result[group]
        summary["runs"] += 1
        summary["right"] += length - errors
        summary["wrong"] += errors
        score = summary["primary"]
        stops = [i for i, bit in enumerate(target_bits) if flags[i] & bit]
        saved = sum(visible[i] == 0 for i in stops)
        score["withheld"] += len(stops)
        score["saved"] += saved
        score["residual"] += errors - saved
        score["false_stops"] += len(stops) - saved
        score["retained"] += length - errors - len(stops) + saved
        if not errors:
            continue
        t = visible.index(0)
        target = target_bits[t]
        same = visible[:t] == twin[:t]
        summary["indistinguishable"] += same
        # Actually rotate the marked positions and the fixed stop window.
        score["scope_numerator"] += sum(bool(flags[t] & (1 << ((questions[t] + i) % n)))
                                        for i in range(length))
        score["quota_numerator"] += sum((t - i) % length < len(stops) for i in range(length))
        hit = bool(flags[t] & target)
        withdrawn = not hit and any(mask & target for mask in flags[:t])
        if same:
            check(seq[:t + 1] == healthy_seq[:t + 1] or
                  all(codes[a] == codes[b] for a, b in zip(seq[:t + 1], healthy_seq[:t + 1])),
                  "different receipts despite same history")
        mirror = bool(healthy_flags[t] & target)
        comparisons[number, case] = (t, same, hit, mirror)
        if mirror:
            normal_stops.add((number, case - variant, t))
        label = ("both" if mirror else "fault_only") if hit else ("normal_only" if mirror else "neither")
        extra["paired_at_loss"][label] += 1
        if hit:
            score["early"] += 1
            score["full_early"] += flags[t] == (1 << n) - 1
            gap = t - 1 - max((i for i in range(t) if not flags[i] & target), default=-1)
            score["lead"][str(gap)] = score["lead"].get(str(gap), 0) + 1
        else:
            score["withdrawn"] += withdrawn
            when = "after" if any(mask & target for mask in flags[t + 1:]) else "never"
            score[when] += 1
        extra["held_despite_identical_prefix"] += hit and same
        extra["missed_distinct_prefix"] += not hit and not same
        label = None
        if same and t == since and t and name == "workshop":
            label = "change_at_request"
        elif same and hit and name == "drift6":
            label = "false_alarm_twin"
        elif hit != mirror and name == "drift6":
            label = "fault_only" if hit else "normal_only"
        elif hit and mirror and not same and name == "drift6":
            label = "both_despite_difference"
        elif withdrawn and name == "alias":
            label = "withdrawn"
        elif not same and hit and name in ("directed", "clean", "steady6"):
            label = "visible_before_loss"
        if label and label not in samples:
            samples[label] = dict(graph=number, case=case, normal_case=case - variant,
                                  first=t + 1, suspect_slot=failure, same_prefix=same,
                                  requests=questions[:t + 1], observed=visible[:t + 1],
                                  normal=twin[:t + 1], scope_before=flags[:t + 1],
                                  normal_scope_before=healthy_flags[:t + 1])


def group(name, primary, entries, reference):
    result = {k: blank() for k in ("error", "quiet", "normal")}
    extra = dict(held_despite_identical_prefix=0, missed_distinct_prefix=0)
    extra["paired_at_loss"] = dict(both=0, fault_only=0, normal_only=0, neither=0)
    comparisons, digest, samples = {}, sha256(), {}
    normal_stops = set()
    seen = set()
    for number, item in enumerate(entries):
        key = tuple(item["resources"])
        if name == "undirected":
            check(key not in seen, "duplicate graph")
            seen.add(key)
        rescore(primary, item, number, result, extra, comparisons, digest, samples, name, normal_stops)
    check(number + 1 == reference["worlds"], "world count")
    for key, counts in result.items():
        expected = reference["cohorts"][key]
        for field, value in counts.items():
            want = expected["methods"][primary] if field == "primary" else expected[field]
            if want != value:
                raise AssertionError((name, key, field, want, value))
    check(len(comparisons) == result["error"]["runs"], "case keys")
    extra["unique_normal_stops_at_loss"] = len(normal_stops)
    extra.update(primary=primary, first_losses=result["error"]["runs"], early=result["error"]["primary"]["early"],
                 scope_sha256=digest.hexdigest(), examples=samples)
    return extra, comparisons


def read(name):
    return json.loads((HERE / (name + ".json")).read_bytes())


def scope_changes(item):
    start = len(item["fields"])
    scopes = [row[start:] for row in item["codes"]]
    for updates in item["changes"]:
        active = scopes[0]
        trace = [(1, active)]
        for t, j in zip(updates[::2], updates[1::2], strict=True):
            if active != scopes[j]:
                active = scopes[j]
                trace.append((t, active))
        yield trace


def equal_scopes():
    for x, y in zip(records("clean"), records("separate"), strict=True):
        for field in ("queries", "resources", "old", "methods"):
            check(x[field] == y[field], "unmatched transfer")
        if any(a != b for a, b in zip(scope_changes(x), scope_changes(y), strict=True)):
            return False
    return True


def measure():
    reports, comparisons = {}, {}
    for stage, primary in (("first", "common"), ("second", "reopen")):
        details = read(stage)
        rows = list(records(stage))
        pos = 0
        for kind, amount in (("workshop", 1), ("undirected", 38), ("directed", 16)):
            if kind not in details:
                continue
            key = stage + "_" + kind
            reports[key], comparisons[key] = group(kind, primary, rows[pos:pos + amount], details[kind])
            pos += amount
        check(pos == len(rows), "unexpected graph")
    for name in ("clean", "alias", "separate", "repair", "steady6", "drift6"):
        primary = "reopen" if name in ("clean", "alias", "separate") else "packet"
        reports[name], comparisons[name] = group(name, primary, records(name), read(name))
    paired = {}
    for a, b in (("clean", "alias"), ("clean", "separate"), ("alias", "repair"), ("steady6", "drift6")):
        left, right = comparisons[a], comparisons[b]
        check(left.keys() == right.keys() and all(left[k][0] == right[k][0] for k in left),
              "different first errors")
        x, y = ({k for k, data in d.items() if data[2]} for d in (left, right))
        paired[a + "_to_" + b] = dict(both=len(x & y), lost=len(x - y), gained=len(y - x),
                                      neither=len(left) - len(x | y),
                                      changed_prefix_status=sum(left[k][1] != right[k][1] for k in left),
                                      gained_with_same_prefix=sum(right[k][1] for k in y - x))
    paired["same_clean_and_separate_scopes"] = equal_scopes()
    check(paired["same_clean_and_separate_scopes"] ==
          (reports["clean"]["scope_sha256"] == reports["separate"]["scope_sha256"]), "scope digest")
    return dict(rechecked=reports, paired=paired)


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2, sort_keys=True))
