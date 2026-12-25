from unittest import TestCase
from . import chains,traces,surface


class Spans(TestCase):
    def test_grouping(self):
        txt='x<5 and y<8 and x+y>1 and x-y<4 and x-y>-7'
        target=set(surface.select('x<5 and y<8'))
        self.assertFalse(traces.components(txt,target)['active'])
        for expr in [txt,'(x<5 and y<8) and x+y>1 and x-y<4 and x-y>-7']:
            masks=[(s,edits) for cells,s,edits in chains.spans(expr) if cells==target]
            self.assertEqual(len(masks),1)
            self.assertEqual([z['area'] for z in masks[0][1]],[0,70])

    def test_no_nonadjacent_or_inactive_parts(self):
        goal=set(surface.select('x<5 and y<8'))
        for expr in [None,'x<5 and y<8','x<5 and x+y>1 and y<8','0*(x<5 and y<8 and x+y>1)']:
            self.assertFalse([s for cells,s,z in chains.spans(expr) if cells==goal])
