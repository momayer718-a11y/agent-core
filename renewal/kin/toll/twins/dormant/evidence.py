"""Build in-memory evidence from public visits. Never materialize or run a visitor."""
import json
from . import (world as w, tariff, cold, channel, habit, recurrence,
               repeats, draw, map_paths, probes, shock, splice, unlabeled,
               geometry, opportunities, figures, blanks, readout)
from .surface import require,dump


def canonical(value):
    return (value if isinstance(value,str) else dump(value)).rstrip()+'\n'


def early(h):
    require({k for k,r in h.items() if r['case']['gen']<=12}==
            {w.key(g,b,t) for g in range(1,13) for b,t in w.order(g)},'incomplete cold period')
    h={k:r for k,r in h.items() if r['case']['gen']<=12}
    waves=cold.compute(h)
    c=channel.compute(h)
    fees=tariff.compute(h)
    events=recurrence.compute(h)
    repeated=repeats.compute(h,12)
    pred=habit.compare(h,json.loads((w.HERE/'habit.json').read_text()))
    return {'cold.json':waves,'COLD-12.md':cold.summary(waves),
            'channel.json':c,'price.json':fees,'PRICE.md':tariff.report(fees),'recurrence.json':events,'RECURRENCE.md':recurrence.report(events),
            'repeats.json':repeated,'REPEATS-12.md':repeats.report(repeated),
            'habit-score.json':pred,'HABIT.md':habit.report(pred),
            'free.svg':map_paths.map_all(h,'F'),'charged.svg':map_paths.map_all(h,'P'),
            'continuity.svg':map_paths.contrast(h)}


def late(h):
    d=probes.compute(h)
    cuts=splice.prove(h,13)
    free=unlabeled.compute(h,d)
    cases=opportunities.analyze(h,d)
    shape=geometry.compute(d)
    empty=blanks.compute(h,d)
    output=readout.compute(d)
    for mode in 'WENZ':
        v=cuts['totals'][mode]['joint']
        t=free['totals'][mode]
        require(v['original']+v['fixed']==t['own'],'before switching')
        if cuts['movable']==28:
            require(v['exchanged']==t['opposite'],'after switching')
    return {'probes.json':d,'SHOCK.md':shock.comparison(d),
            'SPECIFICITY.md':shock.specificity(d),'cuts.json':cuts,'CUTS-13.md':splice.report(cuts),
            'unlabeled.json':free,'UNLABELED.md':unlabeled.report(free),
            'readout.json':output,'READOUT.md':readout.report(output),
            'blanks.json':empty,'BLANKS.md':blanks.report(empty),
            'geometry.json':shape,'GEOMETRY.md':geometry.report(shape),
            'opportunities.json':cases,'OPPORTUNITIES.md':opportunities.report(cases),
            'echo.svg':figures.echo(h),'outcomes.svg':figures.reconstruction(d,free),
            'fifteen.svg':figures.case_fifteen(h)}
