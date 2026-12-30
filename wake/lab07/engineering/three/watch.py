"""Blind observer. Only the old log and successive completed events enter."""

import json
import sys


def freeze(history):
    responses, traces = {}, {}
    for query, mode, outcome, marks in history:
        responses.setdefault(query, set())
        if outcome is not None:
            responses[query].add(outcome)
        if outcome == 1:
            traces.setdefault((query, mode), set()).add(marks)
    proposals = [next(iter(v)) if len(v) == 1 else None
                 for v in (responses[i] for i in range(len(responses)))]
    matched = {key: next(iter(v)) for key, v in traces.items() if len(v) == 1}
    return proposals, matched


class Watch:
    names = ("wide", "common", "reactive")
    fields = ("candidate",)
    start = (-1, 0)

    def __init__(self, history):
        self.old, self.matched = freeze(history)
        self.any_mark = [0] * len(self.old)
        self.common = [0] * len(self.old)
        for (q, mode), marks in self.matched.items():
            if self.old[q] == 1:
                if not self.any_mark[q]:
                    self.common[q] = marks
                else:
                    self.common[q] &= marks
                self.any_mark[q] |= marks

    def observe(self, state, event):
        candidate, reactive = state
        q, mode, outcome, marks = event
        if outcome is not None and self.old[q] is not None and outcome != self.old[q]:
            reactive |= 1 << q
        if outcome == self.old[q] == 1:
            lost = self.matched.get((q, mode), 0) & ~marks
            if lost:
                candidate &= lost
        return candidate, reactive

    def scope(self, support, candidate):
        if candidate <= 0:
            return 0
        return sum(1 << q for q, footprint in enumerate(support) if footprint & candidate)

    def notice(self, state):
        candidate, reactive = state
        return [candidate, self.scope(self.any_mark, candidate),
                self.scope(self.common, candidate), reactive]


def serve(cls):
    # Each track has independent state. The cache memoizes only pure calls.
    history, copies = json.loads(sys.stdin.buffer.readline())
    policy = cls(history)
    states = [policy.start] * copies
    codes, transitions = {}, {}

    def reply(initial):
        new = []
        for state in states:
            if state not in codes:
                codes[state] = len(codes)
                new.append(policy.notice(state))
        header = [policy.old, policy.fields, policy.names] if initial else []
        print(json.dumps([header, new, [codes[s] for s in states]], separators=(",", ":")), flush=True)

    reply(True)
    for line in sys.stdin.buffer:
        events = json.loads(line)
        if len(events) != copies:
            raise ValueError("incomplete observation batch")
        for i, event in enumerate(events):
            key = states[i], tuple(event)
            if key not in transitions:
                transitions[key] = policy.observe(states[i], event)
            states[i] = transitions[key]
        reply(False)


if __name__ == "__main__":
    serve(Watch)
