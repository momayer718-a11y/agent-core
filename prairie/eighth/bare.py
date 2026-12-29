"""All light mirror boards for one full strip and a prearranged first kick."""
from collections import Counter
from world import CAP, road, emit, update

N = 6
BITS = N*N
WAYS = 1 << BITS
LIMIT = 8_000_000
TURNS = road(6, 0), road(6, -1)


class Survey:
    def __init__(self, heading):
        self.h = heading
        self.start = 3*4 + heading
        self.nodes = self.leaves = 0
        self.hist = Counter()
        self.totals = Counter()
        self.witness = {}
        self.active = Counter()

    def terminal(self, mask, bits, status, t=0, hits=0, far=-1, miss=-2, mute=-2):
        self.leaves += 1
        weight = 1 << (BITS-mask.bit_count())
        self.hist[status, mask.bit_count()] += 1
        self.totals[status] += weight
        if status == 'active':
            self.active[far, miss, mute, t, hits] += weight
            if miss == -1 or mute == -1:
                self.totals['control_unknown'] += weight
            if miss > 0 and mute > 0:
                self.totals['both'] += weight
                if far:
                    self.totals['strong'] += weight
        key = (status, far, int(miss>0), int(mute>0))
        if key not in self.witness or bits < self.witness[key][0]:
            self.witness[key] = (bits, mask, t, hits, miss, mute)

    def branch(self, mask, bits, cell, stage, data, info, seen):
        if self.nodes >= LIMIT:
            self.terminal(mask, bits, "budget")
            return
        self.nodes += 1
        flag = 1 << cell
        for side in (0, flag):
            self.walk(mask|flag, bits|side, stage, data, info, seen)

    def walk(self, mask, bits, stage, data, info, seen):
        # Stages 0 and 2-3 are physical trajectories. Stage 1 follows the unforced orbit.
        t, z, q, count = data
        pushed = []
        try:
            while t < CAP:
                if stage == 1:
                    if z//4 < 2 or (t and z == self.start):
                        self.follow(mask, bits, 2, (*info, int(z//4 >= 2)))
                        return
                else:
                    key = (t%N, z, q)
                    # The first step in 'miss' and 'mute' is different from a return to it.
                    if stage == 0 or t:
                        if key in seen:
                            j, prior = seen[key]
                            if stage == 0:
                                if count > prior:
                                    self.follow(mask, bits, 1, (t-j, count-prior))
                                else:
                                    self.terminal(mask, bits, 'quiet', t-j)
                            else:
                                self.controlled(mask, bits, stage, info, 0)
                            return
                        # Do not push before a branch. Its children still have to process this step.
                if not (mask >> (z//4) & 1):
                    self.branch(mask, bits, z//4, stage, (t,z,q,count), info, seen)
                    return
                turn = bits >> (z//4) & 1
                if stage == 1:
                    z = TURNS[turn][z][0]
                    t += 1
                    continue
                if stage == 0 or t:
                    seen[key] = (t, count)
                    pushed.append(key)
                x = t%6
                signal = bool(q[x]) and z//4 == (x+3)%6
                if stage == 2 and t == 0 or stage == 3 and t and x == 0:
                    signal = False
                count += bool(signal and not x)
                z, edge = TURNS[turn ^ signal][z]
                q = update(q, edge, -1, 16)
                t += 1
                if not q[0]:
                    if stage == 0:
                        self.terminal(mask, bits, 'gap', t)
                    else:
                        self.controlled(mask, bits, stage, info, t)
                    return
            if stage == 0:
                self.terminal(mask, bits, 'cap')
            else:
                assert stage > 1
                self.controlled(mask, bits, stage, info, -1)
        finally:
            for key in pushed:
                del seen[key]

    def controlled(self, mask, bits, stage, info, value):
        if stage == 2:
            self.follow(mask, bits, 3, (*info, value))
        else:
            self.terminal(mask, bits, 'active', *info, value)

    def follow(self, mask, bits, stage, info):
        self.walk(mask, bits, stage, (0, self.start, (16,0,0,0,0,0), 0), info, {})


def run():
    detail, summ, witnesses, leaves = [], [], [], []
    names = "gap quiet active both strong budget cap control_unknown"
    for heading in range(4):
        s = Survey(heading)
        s.follow(0, 0, 0, ())
        assert s.leaves == s.nodes + 1
        assert sum(s.totals[k] for k in ("gap","quiet","active","budget","cap")) == WAYS
        assert sum(s.active.values()) == s.totals["active"]
        print(heading, s.nodes, s.totals, flush=True)
        summ.append((heading, s.nodes, s.leaves, *(s.totals[k] for k in names.split())))
        leaves.extend((heading, k, size, n, n * (1 << (BITS-size)))
                      for (k, size), n in sorted(s.hist.items()))
        detail.extend((heading, *key, v) for key, v in sorted(s.active.items()))
        witnesses.extend((heading, *k, *r) for k,r in sorted(s.witness.items()))
    emit("bare.csv", "heading nodes leaves "+names, summ)
    emit("field.csv", "heading result known leaves weight", leaves)
    emit("clean.csv", "heading far miss mute period hits weight", detail)
    emit("maps.csv", "heading result far miss_gap mute_gap bits mask time hits miss mute", witnesses)


if __name__ == "__main__":
    run()
