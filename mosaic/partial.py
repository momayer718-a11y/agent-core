"""Secondary content check from TRACE and a post-hoc check omitting perfect matches."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import sys

from . import decoder, drift, fog, host, measure, tide


def omit_equal(mats):
    # Decide to exclude before looking at which column is the actual parent.
    # A tied row always earns 1/3, including under every permutation.
    masked=[[[0,0,0] if max(row)==16 else row for row in mat] for mat in mats]
    excluded=sum(max(row)==16 for mat in mats for row in mat)
    value,tail,_=decoder.permutations_total(masked)
    return (value-Fraction(excluded,3),3*len(mats)-excluded,tail)


def compare_simple(data):
    """Swap just the two simple records on the same eight marked sites."""
    for phase in 'pfs':
        own, swapped, effects = [], [], []
        for i in drift.ISLES:
            labels = drift.land(i).labels
            x, y = (measure.marks(data[i, phase, a]) for a in 'XY')
            def agree(a, b):
                return measure.fit(a, labels[b], measure.MARKED)
            own.append((agree(x, 'X') + agree(y, 'Y')) / 2)
            swapped.append((agree(x, 'Y') + agree(y, 'X')) / 2)
            effects.append(own[-1] - swapped[-1])
        print('simple marks', phase, 'self', sum(own) / len(own),
              'exchanged', sum(swapped) / len(swapped), 'island delta', effects,
              'two-sided', measure.flip_reference(effects)[1])


def report(root):
    old=host.audit(root)
    first=tide.read(root/'tide',old)
    masked=fog.read(root/'fog',old,first)
    second=drift.read(root/'drift')
    compare_simple(second)
    for cohort,branches,indices,candidates,g,arms in [
            ('original',[first,masked],host.ISLANDS,first,4,'ytu'),
            ('fresh',[second,second],drift.ISLES,second,0,'XYM')]:
        for label,data in zip('sf',branches,strict=True):
            mats=[]
            convergence=Counter()
            for i in indices:
                out=[measure.marks(data[i,g or label,a]) for a in arms]
                prior=[measure.marks(candidates[i,3 if g else 'p',a]) for a in arms]
                mats.append(decoder.match(out,prior,host.SITES))
                convergence[len({tuple(r if r[0]>0 else [-j for j in r]) for r in out})]+=1
            credit,n,p=omit_equal(mats)
            counts=Counter(row[j] for m in mats for j,row in enumerate(m))
            print('partial',cohort,label,'excluding any exact hit',credit,'of',n,
                  'chance',Fraction(n,3),'upper tail',float(p),
                  'all fit counts',dict(sorted(counts.items())),
                  'distinct replies per island',dict(sorted(convergence.items())))


if __name__=='__main__':
    report(Path(sys.argv[1]).resolve())
