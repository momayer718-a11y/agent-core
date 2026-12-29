"""Offline contact-level witnesses from the five surveys."""
from itertools import combinations
from ask import Bench, sense, calibration, load, seed


class Clips:
    """Erase each teaching row immediately. Keep unary and pair contacts only."""
    def __init__(self, width, omit=()):
        self.values = [set() for _ in range(width)]
        self.edges = {edge: set() for edge in combinations(range(width), 2) if edge not in omit}

    def show(self, row):
        for i, value in enumerate(row):
            self.values[i].add(value)
        for (i, j), contacts in self.edges.items():
            contacts.add((row[i], row[j]))

    def run(self, query):
        live = [s.copy() for s in self.values]
        for i, value in enumerate(query):
            live[i].intersection_update({value})
        history = []
        while True:
            old = [s.copy() for s in live]
            for (i, j), relation in self.edges.items():
                live[i].intersection_update(a for a, b in relation if b in old[j])
                live[j].intersection_update(b for a, b in relation if a in old[i])
            if old == live:
                break
            history.append([''.join(sorted(s)) for s in live[len(query):]])
        return history, live[-1] if all(live) else set()


def link():
    for omit in ([(2, 3)], []):
        clips = Clips(5, omit)
        for row in zip('0011', '0101', '0112', '0120', '0001'):
            clips.show(row)
        history, possible = clips.run('11')
        print('cut' if omit else 'linked', 'A B response', history, sorted(possible))
        if possible != (set('01') if omit else {'1'}):
            raise ValueError(history)


def show_questions(table):
    # Only the evaluator below may read the table, and only for the answers.
    n = len(table).bit_length()-1
    unit = Bench(n)
    layout = calibration(n)

    def respond(x):
        bit = int(table[int(x, 2)])
        unit.show(sense(layout, x), bit)
        print('ask', x, 'received', bit)

    for x in seed(n):
        respond(x)
    for pair in combinations(range(1, n+1), 2):
        x = load(n, pair)
        if unit.offer(sense(layout, x)) == 3:
            respond(x)
    predictions = ''.join('!01?'[unit.offer(sense(layout, format(i, '0%db' % n)))]
                          for i in range(1 << n))
    print('predicted', predictions, 'actual', table)
    return predictions


if __name__ == '__main__':
    link()
    if show_questions('00110011') != '00110011':
        raise ValueError('middle switch')
    if show_questions('0110') != '1110':
        raise ValueError('missed the out-of-class counterexample')
