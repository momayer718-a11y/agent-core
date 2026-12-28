from field import groups, orders, play, both
from itertools import product

points = range(2,8)


def graph(arrows):
    return [list(range(12)) if j is None else
            [j]+[i for i in range(12) if i != j]
            for j in (None,None,*arrows,None,None,None,None,2,5)]


def opposite(arrows):
    path = [2]
    for _ in points:
        path.append(arrows[path[-1]-2])
    return len(set(path[:-1]))==6 and path[3]==5 and path[-1]==2


def census():
    for a in product(*[[j for j in points if j!=i] for i in points]):
        t = graph(a)
        q = play(t,'0000')+play(t,'1111')
        yield (''.join(map(str,a)), q, int(opposite(a)),
               ''.join(str(int(min(p[:4])<'2')+2*int(min(p[4:])<'2'))
                       for p in (play(t,s) for s in orders)))


if __name__ == '__main__':
    for row in census():
        print(*row)
