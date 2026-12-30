"""Show what happens if only the first short-interval update is omitted."""

import argparse
import csv
import sys

from audit_free import advance, program
from clockcheck import words


DEFAULT = "11_00_00_00_6"


def parse_case(text):
    parts = text.split("_")
    if len(parts) != 5 or len(parts[0]) not in (2, 3):
        raise ValueError("expected B_C_D_E_h")
    b, c, d, e, h = parts
    leaders, tails = words(len(b))
    if b not in leaders or any(w not in tails for w in (c, d, e)):
        raise ValueError("outside the registered schedules")
    if h not in {str(i) for i in range(20)}:
        raise ValueError("expected an early-arrival phase from 0 to 19")
    return b, c, d, e, int(h)


def timeline(key, count):
    omitted = natural = (0, 0, 0, 0)
    cumulative = 0
    for n, (offset, short) in enumerate(program(key, count)):
        next_old, old, _ = advance(omitted, offset, short, 6 <= n < 18)
        next_new, new, _ = advance(natural, offset, short)
        cumulative += sum(new)-sum(old)
        arrivals = tuple(16*n+4+x for x in offset)
        yield n, arrivals, short, omitted, natural, old, new, cumulative
        omitted, natural = next_old, next_new


def jobs(rows):
    yield ("round", "arm", "party", "arrive", "wait", "send", "done", "known",
           "duration", "mask_short_A", "cumulative_net")
    for n, arrival, early, old, new, before, after, net in rows:
        for arm, state, times in (("omit_once", old, before), ("natural", new, after)):
            waits = (state[0], 0, *state[1:])
            for i, party in enumerate("ABCDE"):
                at = arrival[i]
                done = at+times[i]
                omit = arm == "omit_once" and party == "A" and 6 <= n < 18 and early
                yield (n, arm, party, at, waits[i], at+waits[i], done, done,
                       times[i], int(omit), net)


def fmt(values):
    return "".join(map(str, values))


def main():
    parser = argparse.ArgumentParser(description="比较只漏一次与正常更新的实际逐件记录")
    parser.add_argument("key", nargs="?", default=DEFAULT, type=parse_case)
    parser.add_argument("--rounds", type=int, default=68, help="显示的总轮数")
    parser.add_argument("--jobs", action="store_true", help="逐件输出两组完整工作记录")
    if (args := parser.parse_args()).rounds <= 0:
        parser.error("需要正整数轮数")
    rows = timeline(args.key, args.rounds)
    if args.jobs:
        csv.writer(sys.stdout, lineterminator="\n").writerows(jobs(rows))
        return
    print("现场", "_".join(map(str, args.key)), "。A、C、D、E 的等待位各占一格，B 始终立即。")
    print("耗时依 A、B、C、D、E 排列。累计为自然减漏一次，正值表示多花时间。")
    print("轮号 短间隔  漏一次等待  自然等待  漏一次耗时  自然耗时   累计")
    for n, _, short, old, new, before, after, net in rows:
        print(f"{n:4} {int(short):5} {fmt(old):>10} {fmt(new):>9} "
              f"{fmt(before):>11} {fmt(after):>9} {net:7}")


if __name__ == "__main__":
    main()
