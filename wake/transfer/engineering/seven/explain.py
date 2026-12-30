"""Read a single registered intervention with the independent event queues."""

from argparse import ArgumentParser

from check_analogue import reproduce
from clockwork import check, clock, run, stream
from crosscheck import Independent, strict_old


DEFAULT = "011_100_000_1_3"


def parse_case(label):
    try:
        b, c, d, s, h = label.split("_")
        length = len(b)
        shift, phase = int(s), int(h)
    except ValueError:
        raise ValueError("expected b_c_d_s_h") from None
    check(length in (3, 4) and len(c) == len(d) == length, "word lengths")
    check(set(b+c+d) <= {"0", "1"}, "binary words")
    check(all(word.count("1") in (0, 1, length) for word in (c, d)), "side rhythm")
    check(0 <= shift < length and 0 <= phase < 5, "phase")
    return b, c, d, shift, phase


def total(rows):
    return tuple(map(sum, zip(*(r[-1] for r in rows)))) if rows else (0, 0, 0, 0)


def pulse(label=DEFAULT, route="D1", mode="Y", at=None):
    key = parse_case(label)
    check(route in ("C0", "C1", "D1") and mode in ("X", "Y", "Z", "K"), "select policy")
    program = stream(key)
    cut = 6+10*len(key[0])
    width = len(program)-cut
    keep = run(program, route, "K")
    old = strict_old(keep, run(program, route, "I"))
    if mode == "Z":
        code, _, _, states = reproduce(program, route, False)
        trace = bytes.fromhex(code)
    else:
        trace, _, _, states, _ = run(program, route, mode)
    if mode == "K":
        check(at is not None and cut <= at < len(program) and not program[at][2],
              "K requires a regular decision in the evaluation window")
    else:
        singles = [i for i in range(cut+1, len(trace)-1)
                   if trace[i-1] >= 64 > trace[i] and trace[i+1] >= 64]
        check(bool(singles), "no strict exception")
        check(at in (None, singles[0]), "only the first recorded single is evaluated")
        at = singles[0]
    # The history below is the complete local view up to the current choice.
    visible = []
    for n, (day, uv, _) in enumerate(program[:at+1]):
        gap = 16+day[0]-program[n-1][0][0] if n else None
        past = (trace[n] & 112) if n < at else None
        visible.append((uv, gap, past))

    proof = Independent(program, route, cut).compare(at, states[at])
    start, period = proof[5:7]
    left = right = states[at]
    lines = []
    entrance = None
    for step in range(start+period+1):
        day, uv, short = program[cut+(at+step-cut) % width]
        if step == 1+start:
            entrance = (left, right)
        a = clock(route, day, 1, *left)
        b = clock(route, day, int(step > 0), *right)
        delta = tuple(v-u for u, v in zip(a[1], b[1]))
        section = "now" if not step else ("pre" if step <= start else "cycle")
        lines.append((at+step, section, left, right, delta))
        left, right = a[2], b[2]
    check((left, right) == entrance and period % width == 0, "cycle does not close")
    check(total(lines[:start+1]) == tuple(proof[10:14]), "initial cost")
    check(total(lines[start+1:]) == tuple(proof[14:]), "cycle cost")
    return at, old, tuple(visible), proof, lines


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--case", default=DEFAULT)
    cli.add_argument("--route", choices=["C0", "C1", "D1"], default="D1")
    cli.add_argument("--mode", choices=["K", "X", "Y", "Z"], default="Y",
                     help="first strict single in X/Y/Z or one ordinary job on K")
    cli.add_argument("--at", type=int, help="zero-based decision, required on K")
    args = cli.parse_args()
    try:
        at, old, visible, proof, lines = pulse(args.case, args.route, args.mode, args.at)
    except ValueError as error:
        cli.error(str(error))
    print("case", args.case, args.route, args.mode, "decision", at, "old gain", old)
    print("Current prep and gap", visible[-1][:2])
    print("Future merge (-1 means never), transient, period", *proof[4:7])
    print("A waits in both arms after now. Cost change = release minus keep.")
    print("round   part   C,D keep  C,D release   A   B   C   D")
    for n, part, left, right, diff in lines:
        print(f"{n:5}  {part:>5}   {str(left):>8}   {str(right):>9}",
              " ".join(f"{v:3}" for v in diff))
    print("Through transient", *proof[10:14])
    print("One full repeating cycle", *proof[14:])


if __name__ == "__main__":
    main()
