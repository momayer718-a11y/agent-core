"""Physical trace for the six-source witness. No matching logic in the hardware."""
import json

MODES = ('closed','idle','over','work','discard','halt','locked','reverse','reset')
N = 6
LAP = 6*N
OBSERVE = LAP+11


def line(order,mode):
    # One horizontal job. Its destination never enters the movement rule.
    working = mode not in ('closed','idle')
    shared = working and mode!='over'
    delivered = working and mode!='discard'
    length = 3*len(order)
    carts = [i%3==0 for i in range(length)]
    hist = []
    conflict = 0
    for t in range(OBSERVE+LAP):
        if mode=='reset' and t==LAP:
            carts = [i%3==0 for i in range(length)]
        move = [here and not carts[(i+1)%length] for i,here in enumerate(carts)]
        if t==0 and shared:
            if mode=='halt':
                conflict = sum(move)
                move = [False]*length
            else:
                conflict = int(move[0])
                move[0] = False
        jobs = [0]*N
        for k,plant in enumerate(order):
            jobs[plant] += move[3*k]
        hist.append(jobs)
        carts = [(here and not move[i]) or move[i-1] for i,here in enumerate(carts)]
        if sum(carts)!=len(order):
            raise ArithmeticError('circulating cars')
    return hist,[int(working),int(delivered),conflict]


class Sorter:
    def __init__(self,distance_points,locked,backwards):
        self.gauges = distance_points
        self.locked = locked
        self.priority = range(N-1,-1,-1) if backwards else range(N)
        self.pads = [[[4]*distance_points for _ in range(N)] for _ in range(N)]

    def masks(self):
        return [sum(1<<i for i,plates in enumerate(row) if any(plates))
                for row in self.pads]

    def step(self,rail,outlets):
        # Only the number of falls at each point is available here.
        for count,row in zip(outlets,self.pads):
            if not self.locked:
                for i,plates in enumerate(row):
                    for k in range(self.gauges):
                        plates[k] = max(0,plates[k]-abs(count-rail[k][i]))
        return [next((i for i in self.priority if any(row[i])),None)
                for row in self.pads]


def run(folded,points,mode):
    order = list(range(N))
    order += order[::-1] if folded else order[:]
    loads,side = line(order,mode)
    def arrivals(t):
        if t<0:
            return [2*int(t%3==0)]*N
        return loads[t]
    machine = Sorter(points,mode=='locked',mode=='reverse')
    changes = [[-1,machine.masks()]]
    scores = [[0,0,0],[0,0,0],[0,0,0]]
    for t in range(OBSERVE+LAP):
        taps = [arrivals(t-5-3*k) for k in range(points)]
        outlets = list(reversed(arrivals(t-8)))
        where = machine.step(taps,outlets)
        current = machine.masks()
        if current!=changes[-1][1]:
            changes.append([t,current])
        for j,(count,bin_index) in enumerate(zip(outlets,where)):
            result = 2 if bin_index is None else int(bin_index!=N-1-j)
            scores[0 if t<5 else 1 if t<OBSERVE else 2][result] += count
    return dict(folded=folded,points=points,mode=mode,load=side,changes=changes,scores=scores)


def survey():
    for folded in (False,True):
        for points in (1,3):
            for mode in MODES:
                yield run(folded,points,mode)


if __name__=='__main__':
    for row in survey():
        print(json.dumps(row,separators=(',',':')))
