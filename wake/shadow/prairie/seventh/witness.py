"""Replay the same 288 replies from two fixed physical worlds and their next test."""
from blind import by_votes, placement, U
from fault import diagnose


def play(shift):
    H = U[:10] if shift else (9, 16, 17, 18, 26, 35, 44, 53, 62, 71)
    bad = 17 if shift else 9
    h = min(set(U)-set(H))
    locations = {addr: i for i, addr in enumerate(placement(h, H))}
    log = []

    def ask(pair):
        cuts = (1, 2, locations[pair[0]], locations[pair[1]])
        final = list(by_votes(shift, cuts))[-1]
        truth = int(0 not in final)
        if bad in pair:
            reply = int(pair in ((9, 17), (17, 18)))
        else:
            reply = truth
        log.append((pair, truth, reply))
        return reply

    result = diagnose(ask)
    return result, log


def run():
    a, left = play(0)
    b, right = play(1)
    assert (a, b) == ('O', 'M') and len(left) == len(right) == 289
    lines = ['局号   未知对    原地实情/回执    移动实情/回执   （1 表示失败）']
    for i, ((p, x, y), (q, z, w)) in enumerate(zip(left, right), 1):
        assert p == q and (y != w) == (i == 289)
        if x or y or z or w or i > 280:
            lines.append(f'{i:3}    {p!s:9}    {x}/{y}               {z}/{w}')
    assert left[-1] == ((16, 18), 1, 1)
    lines.append('其余各局都送达且如实报告。前 288 局同答，第 289 局分开。')
    return lines


if __name__ == '__main__':
    print(*run(), sep='\n')
