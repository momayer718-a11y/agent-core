"""Counterfactuals for two different, overlapping parts of the 31st founder."""
from . import book,check,world,traces
from .surface import require


def results(h):
    previous=h['31-F0']
    current=h['31-P1']
    parent=previous['info']['end']
    successor=current['info']['end']
    columns=set(check.exact('x%5==4'))
    scattered=set(check.exact('y==(7*x+12)%23'))
    require(scattered=={15,32,69,86} and scattered&columns=={69},'different reference')
    for row in [previous,current]:
        require(traces.components(row['info']['end'],columns)['active'],'ineffective columns')
    require(not traces.components(successor,scattered)['active'],'full scattered subcondition')
    for expr in (parent, parent.split(' or y==(')[0], parent.replace('x%5==4','0')):
        score=check.independent(expr,previous['view'])
        view=world.view(current['case'],score['picks'])
        require(check.rebuild(current['case'],score['picks'])==view,'different weather')
        known=set(view['fruit'])
        result=check.independent(successor,view)
        yield score['score'],len(columns&known),sorted(scattered&known),result['score']
    for row in [previous,current]:
        keep=check.independent(row['info']['end'].replace('x%5==4','0'),row['view'])
        yield len(row['answer']['picks'])-len(keep['picks']), row['answer']['n']-keep['n']


if __name__=='__main__':
    print(*results(book.replay(strict=False)),sep='\n')
