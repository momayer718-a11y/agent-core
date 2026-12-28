"""Same load after every found prefix. Replay the no-grind secondary hits only."""
from film import history, erode, circuit, reach, write
from search import search


def probe(row):
    w, h, x, _, word = row[:5]
    v = (h-2)*w + x
    target = {v, v+w}
    grind = (True, 0, 0)
    rain = [(False, int(c)//2, int(c)%2) for c in word]
    load = [(True, h-2, 0), (True, h-1, 1)]
    def run(seq, splash):
        track = []
        result = history(w, h, [(v, 2)], seq, splash, trace=track)
        return result, [r[0] for r in track], track

    results = []
    for action in [grind, None]:
        result, hits, tr = run([action]+rain+load, True)
        post = set(tr[-1][1])
        # Simultaneous last two strikes select the same sites on disjoint rows.
        pre = set(tr[-3][1])
        pair = set()
        for event in load:
            pair.update(erode(pre.copy(), w, h, event))
        assert pre-pair == post
        flags = [-2 in reach(circuit(s, w, edges))
                 for s in [post, post | target] for edges in [[v], []]]
        results.append([result, hits, flags])
    # Keep normal primary hits. Clamp secondaries at coordinates seen without the grind.
    sites = set(range(w*h)) - {0}
    replay = []
    for event, hits in zip(rain, results[1][1][1:-2], strict=True):
        hit = erode(sites, w, h, event, False)
        if len(hits) == 2 and hits[1] in sites:
            sites.remove(hits[1])
            hit += hits[1:2]
        replay.append(hit)
    shifted = [run(rain[:i]+[grind]+rain[i:]+load, True)[0]
               for i in range(len(rain)+1)]
    off = [run([action]+rain+load, False)[0] for action in [grind, None]]
    return [w, h, x, word, results, off, [replay, target <= sites], shifted]


def probes():
    for row in search():
        if row[3] == 'found':
            yield probe(row)


if __name__ == '__main__':
    write(probes())
