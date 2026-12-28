"""看过首轮损伤后的探索性读法，在第 13 席之前固定。只动离线副本。"""
from itertools import permutations
from copy import deepcopy
from world import GRAINS, COLORS, SEEDS, order, check, start, schedule, run, branch
import json
from pathlib import Path


def by_row(board):
    result = {}
    for row,g in zip("abc",GRAINS):
        colors = {v for p,v in board.items() if p[0] == row and v in COLORS}
        if len(colors) == 1:
            result[g] = next(iter(colors))
    return result


def extrapolate(w):
    guess = by_row(w["board"])
    if len(set(guess.values())) != 3:
        return None
    guess["羽"] = next(iter(set(COLORS)-set(guess.values())))
    return guess


def experiment(w):
    # 三台都有 a2 与 b2 新压色，对调保留原位置、停用格、色数和纸数。
    swap = deepcopy(w)
    board = swap["board"]
    check(board["a2"] in COLORS and board["b2"] in COLORS and board["a2"] != board["b2"])
    board["a2"],board["b2"] = board["b2"],board["a2"]
    guessed = extrapolate(w)
    altered = extrapolate(swap)
    check(guessed and altered)
    key = order(2,w["ink"])
    selected = order(2,guessed)
    switched = order(2,altered)
    same = sum(dict(zip(labels,guessed.values())) == w["ink"] for labels in permutations(GRAINS))
    return dict(row=by_row(w["board"]),interchanged=by_row(board),key=key,
                selected=selected, switched=switched, menu_matches_of_24=same,
                masked_blank=by_row({}), original_R=sum(w["ink"][g]==v for g,v in by_row(w["board"]).items()))


def replay_first(rows,locks):
    first = {}
    results = {}
    for rec,(stage,seed,arm) in zip(rows[:12],schedule()):
        if not stage:
            first[seed] = run(start(seed),0,rec["calls"])[0]["world"]
        elif arm=="D":
            w = branch(first[seed],"D",locks[str(seed)])
            end = run(w,stage,rec["calls"])[0]["world"]
            results[str(seed)] = dict(before=by_row(w["board"]),**experiment(end))
    check(len(results)==3)
    return results


if __name__=="__main__":
    path=Path(__file__).resolve().parent
    records=list(map(json.loads,(path/"moves.jsonl").read_text(encoding="utf-8").splitlines()))
    print(replay_first(records,json.loads((path/"lock1.json").read_text(encoding="utf-8"))))
