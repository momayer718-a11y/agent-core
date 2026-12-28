"""A fixed prediction for the additional relay. Does not read any participant data."""
from .relay import world as w,metrics as m
from . import world as base,metrics as primary
from .surface import dump,require


def first(view):
    best=max(view['dust'])
    return next(t for t in view['sight'] if view['dust'][t]==best)


def paths():
    expected={}
    heads=[]
    for b in w.SEEDS:
        def seat(g,arm,e):
            t=first(w.panel(b,g,e,arm))
            x=base.steps(b,2)[t]
            links={}
            for a in (w.ROUTES if g==1 else arm if g==2 else ''):
                links[a]=primary.row(b,e,x,w.PHYSICS[a])['result']
            expected[w.key(g,b,arm)]=dict(e=e,t=t,links=links)
            return links
        root=seat(1,'O',1)
        for arm in w.ROUTES:
            mid=seat(2,arm,root[arm])
            seat(3,arm,mid[arm])
            double=root[arm]==mid[arm]==1
            require(double==m.mechanical(b,w.PHYSICS[arm],arm),'mechanical conflict')
            if double:
                heads.append(w.key(2,b,arm))
    require(len(expected)==162,'prediction incomplete')
    return dict(twice=heads,paths=expected)


if __name__=='__main__':
    print(dump(paths()))
