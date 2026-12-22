"""Program synthesis from lamp observations. The solver knows no cube geometry."""

from collections import deque
from dataclasses import dataclass

TAGS = bytes(range(8))
PROBES = (0b10101010, 0b11001100, 0b11110000)


@dataclass(frozen=True)
class Plan:
    source: str
    moves: str
    trials: int

    def save(self, name: str) -> str:
        """The sole handoff is a flat, readable program, including its binding."""
        return f"{name}={self.moves}"


def infer(outputs: tuple[int, ...]) -> bytes:
    """The three fixed inputs give each original position a distinct label."""
    if len(outputs) != len(PROBES) or any(not 0 <= mask <= 255 for mask in outputs):
        raise ValueError("expected the three calibration outputs")
    goal = bytes(
        sum(((mask >> lamp) & 1) << bit for bit, mask in enumerate(outputs))
        for lamp in TAGS
    )
    if sorted(goal) != list(TAGS):
        raise ValueError("observations do not describe a permutation")
    return goal


def execute(moves: str, frame: int) -> int:
    """Physical simulator on bit masks, separate from the search on tagged slots."""
    for op in moves:
        if op == "l":
            frame = (frame >> 1) | ((frame & 1) << 7)
        elif op == "r":
            frame = ((frame << 1) & 255) | (frame >> 7)
        elif op == "s":
            frame = (frame & 252) | ((frame & 1) << 1) | ((frame >> 1) & 1)
        else:
            raise ValueError("invalid move")
    return frame


def _load(text: str) -> tuple[str, str, bytes]:
    if not text:
        return "", "", TAGS
    name, _, moves = text.partition("=")
    if len(name) != 1 or name not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" or not moves:
        raise ValueError("expected one named, nonempty program")
    layout = infer(tuple(execute(moves, frame) for frame in PROBES))
    return name, moves, layout


def synthesize(goals: set[bytes], text: str = "") -> dict[bytes, Plan]:
    """One BFS replays the exact common prefix of separate single-goal searches."""
    name, moves, layout = _load(text)
    pending = goals - {TAGS}
    found = {TAGS: Plan("", "", 0)} if TAGS in goals else {}
    queue = deque([(TAGS, "")])
    seen = {TAGS}
    trials = 0
    while pending and queue:
        state, source = queue.popleft()
        children = [
            ("l", state[1:] + state[:1]),
            ("r", state[-1:] + state[:-1]),
            ("s", state[1:2] + state[:1] + state[2:]),
        ]
        if name:
            children.append((name, bytes(state[i] for i in layout)))
        for op, child in children:
            trials += 1
            if child in seen:
                continue
            seen.add(child)
            program = source + op
            if child in pending:
                pending.remove(child)
                expanded = program.replace(name, moves) if name else program
                found[child] = Plan(program, expanded, trials)
            queue.append((child, program))
    return found


def construct(goal: bytes) -> Plan:
    """Handwritten insertion sort using the moving pair of adjacent contacts."""
    line = list(TAGS)
    cursor = 0
    moves = ""

    def turn(destination: int) -> str:
        distance = (destination - cursor) % 8
        return "l" * distance if distance <= 4 else "r" * (8 - distance)

    for slot, lamp in enumerate(goal):
        pos = line.index(lamp)
        while pos > slot:
            pos -= 1
            moves += turn(pos) + "s"
            cursor = pos
            line[pos], line[pos + 1] = line[pos + 1], line[pos]
    moves += turn(0)
    return Plan(moves, moves, 0)


if __name__ == "__main__":
    # A fresh interpreter can replay one generation without importing the study.
    import json
    import sys
    from dataclasses import asdict

    observations, text = json.load(sys.stdin)
    goal = infer(tuple(observations))
    print(json.dumps(asdict(synthesize({goal}, text)[goal]), sort_keys=True))
