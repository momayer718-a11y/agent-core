"""Independent reconstruction. Work backwards from every rim exit.

Numbers here run clockwise from north. The whole rim is initially open.
Cache interior segments as packed (length, final mirrors, rim port) triples.
Close the rim in a separate operation, never in the interior search.
"""
from array import array
from collections import namedtuple

NORTH, EAST, SOUTH, WEST = range(4)
NO_EXIT = -4
Arc = namedtuple("Arc", "arrival row hits midway final drain steps")
Event = namedtuple("Event", "before pin pout after")


class Interior:
    def __init__(self, h, w):
        self.h, self.w, self.n = h, w, h*w
        self.size = 1 << self.n
        self.cable = []
        self.mirror = []
        self.zero = []
        self.one = []
        self.rim = []
        for i in range(h*w):
            for face in range(4):
                self.mirror.append(2**(h*w-1-i))
                self.zero.append(i*4 + (3,2,1,0)[face])
                self.one.append(i*4 + (1,0,3,2)[face])
                dest = (i-w,i+1,i+w,i-1)[face]
                if dest < 0 or dest >= h*w or (face in (1,3) and dest//w != i//w):
                    self.cable.append(-1)
                    self.rim.append(i*4+face)
                else:
                    self.cable.append(4*dest + (face+2)%4)
        self.faces = [array("Q",[0])*self.size if p in self.rim else None
                      for p in range(4*self.n)]
        self.fill()

    def fill(self):
        # Undo a flip BEFORE identifying the incoming side.
        flags, zero, one, cable = self.mirror, self.zero, self.one, self.cable
        faces, shift = self.faces, self.n+6
        for out in self.rim:
            for final in range(self.size):
                p, v, distance = out, final, 0
                while p != -1:
                    distance += 1
                    flag = flags[p]
                    v ^= flag
                    start = one[p] if v & flag else zero[p]
                    p = cable[start]
                assert faces[start][v] == 0
                faces[start][v] = (distance << shift) + (final << 6) + out
        assert all(all(faces[p]) for p in self.rim)

    def unravel(self, end, state, events):
        buf = []
        while end != -1:
            old = state ^ self.mirror[end]
            pin = self.one[end] if old & self.mirror[end] else self.zero[end]
            buf.append(Event(old,pin,end,state))
            end, state = self.cable[pin], old
        events.extend(reversed(buf))


class Rim:
    def __init__(self, inner, mode, entrance, option, swap=None, sealed=None):
        self.inner = inner
        self.initial = 4*entrance*inner.w + WEST
        self.mode = mode
        self.routes = list(inner.cable)
        for p in inner.rim:
            face = p%4
            row = (p//4)//inner.w
            self.routes[p] = p
            if face == NORTH and mode == 3:
                self.routes[p] = 4*option + NORTH
            if face == WEST and (row == entrance or mode == 2 and option & (2**row)):
                self.routes[p] = -1
            if face == EAST and swap and row in swap:
                target = sum(swap)-row
                self.routes[p] = p + 4*(target-row)*inner.w
        if sealed:
            i,j = sealed
            for p,d in enumerate(inner.cable):
                if {p//4,d//4} == {i,j}:
                    self.routes[p] = p

    def run(self, x, *, record=None, start=None):
        b = self.inner
        faces, shift, mask = b.faces, b.n+6, b.size-1
        boundary = self.routes
        p = self.initial if start is None else start
        t, visits = 0, 0
        arrival = row = mid = -1
        seen = set()
        while True:
            locator = (x << 6) + p
            if locator in seen:
                return Arc(arrival,row,visits,mid,x,NO_EXIT,t)
            seen.add(locator)
            code = faces[p][x]
            t += code >> shift
            x = (code >> 6) & mask
            end = code & 63
            if record is not None:
                b.unravel(end,x,record)
            if end%4 == EAST:
                visits += 1
                if visits == 1:
                    arrival, row, mid = t, (end//4)//b.w, x
            p = boundary[end]
            if p == -1:
                return Arc(arrival,row,visits,mid,x,(end//4)//b.w,t)

    def stepwise(self, x, start=None, stop=None):
        # Used for temporary interior plugs and exact-length interventions.
        p = self.initial if start is None else start
        b = self.inner
        history = set()
        events = []
        while stop or (p,x) not in history:
            history.add((p,x))
            q = b.one[p] if x & b.mirror[p] else b.zero[p]
            y = x ^ b.mirror[p]
            events.append(Event(x,p,q,y))
            x,p = y,self.routes[q]
            if p == -1:
                return events, "exit"
            if stop and q%4 == EAST and b.cable[q] == -1:
                return events, "touch"
            if stop and len(events) == stop:
                return events, "held"
        return events, "loop"

    def east(self, row):
        return 4*((row+1)*self.inner.w-1)+EAST

    def blocked_result(self, start, earlier):
        events, status = self.stepwise(start)
        if status == "loop":
            return False
        for k,event in enumerate(events,1):
            if event.pout%4 == EAST and self.inner.cable[event.pout] == -1:
                return k < earlier.arrival and event.pout == self.east(earlier.row)
        return False
