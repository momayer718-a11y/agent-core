"""Full word census in the quotient by common translations of the profile."""
from collections import Counter
from itertools import permutations, product


def number(n, digits):
    j = 0
    for k in digits:
        j = n*j + k
    return j


def necklaces(length):
    """Least rotation of each length-L string and number of distinct rotations."""
    a = [0]*(length+1)
    def emit(t,p):
        if t==length+1:
            if length%p==0:
                yield ''.join(map(str,a[1:])),p
            return
        a[t] = a[t-p]
        yield from emit(t+1,p)
        if a[t-p]==0:
            a[t] = 1
            yield from emit(t+1,t)
    yield from emit(1,1)


class Profiles:
    def __init__(self,n):
        self.n = n
        self.digits = list(product(range(n),repeat=n-1))
        self.size = len(self.digits)
        self.full = (1<<self.size)-1
        # Last coordinate stays zero. Adding there subtracts one everywhere else.
        self.inc = [[] for i in range(n)]
        self.hit = []
        goals = list(permutations(range(1,n)))
        for vec in self.digits:
            for y in range(n-1):
                updated = list(vec)
                updated[y] = (updated[y]+1)%n
                self.inc[y].append(number(n,updated))
            self.inc[-1].append(number(n,[(i-1)%n for i in vec]))
            mask = 0
            for p in goals:
                j = number(n,[(k-v)%n for k,v in zip(p,vec)])
                mask |= 1<<j
            self.hit.append(mask)

    def coverage(self,word,origin=0):
        n,hit,inc = self.n,self.hit,self.inc
        y = origin
        offset = 0
        covered = hit[0]
        for _ in range(n*n):
            for step in word:
                if step=='0':
                    offset = inc[y][offset]
                    covered |= hit[offset]
                else:
                    y = (y+1)%n
            if y==origin and not offset:
                return covered
        raise ValueError('profile orbit exceeded its bound')

    def greedy(self):
        missing = self.full
        pos = (0,)*self.n
        chunks = []
        cert = []
        while missing:
            gains = [(m & missing).bit_count() for m in self.hit]
            h = gains.index(max(gains))
            if gains[h]==0:
                raise ValueError('cover incomplete')
            goal = self.digits[h]+(0,)
            for old,new in zip(pos,goal):
                chunks.append('0'*((new-old)%self.n)+'1')
            missing &= ~self.hit[h]
            cert.append((len(cert)+1,''.join(map(str,goal)),gains[h],missing.bit_count()))
            pos = goal
        word = ''.join(chunks)
        if self.coverage(word)!=self.full:
            raise ValueError('constructed word')
        return word,cert


def census(profiles,aggregate,verbose):
    n = profiles.n
    hist = ['length,stays,covered,count,first']
    for length in range(1,19):
        total = wins = 0
        examples = {}
        counts = Counter()
        maximum = -1
        for word,weight in necklaces(length):
            ncovered = profiles.coverage(word).bit_count()
            key = word.count('0'),ncovered
            total += weight
            wins += weight * (ncovered==profiles.size)
            counts[key] += weight
            examples.setdefault(key,word)
            if ncovered>maximum:
                maximum,example = ncovered,word
        if total!=1<<length:
            raise ValueError('rotation multiplicities')
        row = n,length,total,profiles.size,wins,maximum,example
        aggregate.append(','.join(map(str,row)))
        if verbose:
            print(*row,flush=True)
        for key in sorted(counts):
            hist.append(','.join(map(str,(length,*key,counts[key],examples[key]))))
    return hist


def experiment(verbose=False):
    records = {}
    aggregate = ['n,length,words,profiles,full,best,first_best']
    built = ['n,translations,length,word']
    certificate = ['n,step,offset,gained,remaining']
    for n in range(3,7):
        profiles = Profiles(n)
        records['coverage'+str(n)] = census(profiles,aggregate,verbose)
        word,cert = profiles.greedy()
        built.append(f'{n},{len(cert)},{len(word)},{word}')
        certificate.extend(','.join(map(str,(n,*row))) for row in cert)
        if verbose:
            print('greedy',n,len(cert),len(word),flush=True)
    return dict(records,periods=aggregate,programs=built,cover=certificate)


if __name__=='__main__':
    from pathlib import Path
    for name,lines in experiment(True).items():
        Path(name+'.csv').write_text('\n'.join(lines)+'\n')
