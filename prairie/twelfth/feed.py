"""One lagging workpiece in two open chutes. All times include the operation at t."""
from collections import Counter, defaultdict
from tables import launch, table

KINDS = ("follower", "independent", "both", "neither")
LAYOUT = ("far_in", "near_in")


def wheels(n):
    for u in range(1, 1 << n, 2):
        bits = tuple((u >> i) & 1 for i in range(n))
        if all(bits[k:] + bits[:k] != bits for k in range(1, n)):
            yield u, bits


def drive(bits):
    n = len(bits)
    # Begin exactly 64 preceding teeth before the tooth at t=0.
    t = 0
    for _ in range(64):
        t -= 1
        while not bits[t % n]:
            t -= 1
    queue = count = 0
    armed = True
    s = {}
    for j in range(t, 5*n+1):
        queue += bits[j % n]
        if queue and armed and count == 64:
            assert not j
            armed = False
            hit = 0
        else:
            hit = int(queue > 0)
        s[j] = hit
        queue -= hit
        count += hit
    g = bits.index(0)
    assert not queue and not armed and t <= -3*n
    assert [j for j in s if s[j] != bits[j % n]] == [0, g]
    return s, g


def levels(bits, s, g, d, layout, record=False):
    n = len(bits)
    a, b = 1 + max(0, -d), 1 + max(0, d)
    flip = 1 if layout == "far_in" else -1
    q = before = 0
    # Operate the ordinary two rods for two prior periods, starting with zero stock.
    for t in range(-2*n, 0):
        q = max(0, q+flip*(bits[(t-b) % n] - bits[(t-a) % n]))
        if t == -n-1:
            q0 = q
        if t >= -n:
            before = max(before, q)
    assert q == q0
    end = g + max(a, b)
    qs = [q, q, q]
    peak = [before]*3
    hist = []
    for t in range(end + 2*n + 1):
        near, far = s[t-a], s[t-b]
        quiet, twin = bits[(t-a) % n], bits[(t-b) % n]
        for i, change in enumerate((twin-quiet, far-near, twin-near)):
            qs[i] = max(0, qs[i]+flip*change)
            peak[i] = max(qs[i], peak[i])
        if t == end + n:
            settled = qs[:]
        if record:
            hist.append((t, bits[t % n], s[t], near, far, twin, *qs))
    assert settled == qs and peak[0] == before
    return (*peak, hist)


def classify(live, independent):
    return KINDS[(0 if live else 1)] if live != independent else KINDS[2 if live else 3]


def run(write=False):
    results = defaultdict(Counter)
    cases, example = Counter(), {}
    shapes = defaultdict(set)
    # The two lanes are independent functions of their mechanical histories.
    # f vs i, i vs f, f vs f, i vs i and the undisturbed arm share these trajectories.
    for n in range(2, 13):
        for u, word in wheels(n):
            s, g = drive(word)
            root = min(word[j:] + word[:j] for j in range(n))
            for d in range(1-n, n):
                for how in LAYOUT:
                    c0, f, other, _ = levels(word, s, g, d, how)
                    cases[n, how, d, c0, f, other] += 1
                    for c in range(1, n+1):
                        group = results[n, d, how, c]
                        if c < c0:
                            group["preblocked"] += 1
                            continue
                        r = classify(c >= f, c >= other)
                        group[r] += 1
                        if r in KINDS[:2]:
                            example.setdefault((how, r), (n, u, d, how, c))
                            shapes[how, r].add(root)
    columns = ("preblocked", *KINDS)
    table("feed", "n d layout cap "+" ".join(columns),
          ((*key, *(r[x] for x in columns)) for key, r in sorted(results.items())), write)
    table("needs", "n layout d ordinary follower independent cases",
          ((*key, v) for key, v in sorted(cases.items())), write)
    demo = []
    for (layout, name), (n, u, d, how, c) in example.items():
        bits = tuple((u >> j) & 1 for j in range(n))
        *_, hist = levels(bits, *drive(bits), d, how, True)
        live = [1, 1]
        for row in hist:
            for j in range(2):
                live[j] *= int(row[-2+j] <= c)
            demo.append((n, u, d, how, c, name, *row, *live))
        assert classify(*live) == name
    table("early", "n word d layout cap result t regular pressed near driven idle q0 qf qi open_f open_i",
          demo, write)
    for how in LAYOUT:
        tally = Counter()
        for key, r in results.items():
            if key[2] == how:
                tally.update(r)
        print(how, tally, "rings", *(len(shapes[how, key]) for key in KINDS[:2]))
    print("First by layout", example)
    print("Wheels", sum(sum(1 for _ in wheels(n)) for n in range(2,13)))


if __name__ == "__main__":
    launch(run)
