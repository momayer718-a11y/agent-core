from material import *
from math import comb
def check():
    assert len(w.ACTIONS)==882
    test=[metrics.row(71,1,a,'K') for a in w.ACTIONS]
    assert [sum(t[k] for t in test) for k in ('best','novel','echo')]==[12,6,2]
    p=1-comb(870,12)/comb(882,12)
    print('12 distinct',p,p/6)
    for s in range(1,257):
        h=opening(s)
        a=describe(s,2,h,[1]*5)
        b=describe(s,2,[-x for x in h],[-1]*5)
        assert a['readings']==b['readings']
        assert a['contact']==0 and a['readings'][0]==b['readings'][0]
        assert describe(s,2,[],h)['contact'] is None
        assert describe(s,2,h,[-x for x in h])['gain']==0
    print('256 mirror, clear, missed-use controls OK')
if __name__=='__main__':check()
