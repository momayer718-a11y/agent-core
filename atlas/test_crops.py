from unittest import TestCase
from . import crops


def dummy(study):
    h={}
    for s in range(8):
        for j,k in enumerate(crops.row_keys(study,s)):
            f=sorted((i+3*j+s)%100 for i in range(18))
            v=[x for x in range(100) if x%3==j%3] if j%2==0 else []
            h[k]=dict(case=dict(id=k,seed=s,model='gpt-5.6-luna',cost=s%2),view=dict(fruit=f),
                      answer=dict(picks=v,n=len(set(f)&set(v))),nine=s%4,
                      contrast=-14 if j%2 else 20, original=dict(found=j==0,full=True),
                      shifted=dict(found=j==1,full=False))
    return h


class Charts(TestCase):
    def test_reversible(self):
        for study in crops.STUDIES:
            h=dummy(study)
            img=crops.picture(h,study,1)
            crops.verify(img,h,study,1)
            for altered in (img.replace('cx="6" cy="6"','cx="19" cy="6"',1),
                            img.replace(crops.OPEN,'#eeeeee',2),img.replace('view-01','view-11',1)):
                with self.assertRaises(ValueError):
                    crops.verify(altered,h,study,1)
