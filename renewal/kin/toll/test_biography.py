"""Test equal-score equal-emission alternatives directly against archived printed prices."""
import json
import unittest
from . import biography as b, independent as ir, pages, world as w
from .test_cost import fabricated
from .test_children import examples,best


class Biographies(unittest.TestCase):
    def test_alternatives(self):
        h=ir.load(2)
        order=json.loads((ir.HERE/'orders.json').read_text())
        audit=b.gather(pages.replay(1),pages.replay(2))
        ambiguous=[]
        strong=[]
        for v in audit['rows']:
            k=v['id']
            l=order['layout'][str(int(k[:2]))]
            r=h[1][k]
            u=h[2][k]
            raw=(ir.HERE/'first'/(k+'.md')).read_text()
            text=raw.split('```text\n')[1].split('\n```')[0]
            values,_=ir.prices(text,order['panels'][k],l['names'][1])
            opts={z for z,price in values.items() if price-r['fee']==r['value']
                  and (ir.emit(z,l['rotors'][1]) if r['local'] else ir.links(l['base']))==u['mark']}
            self.assertEqual(opts,{ir.decode(t) for t in v['options']})
            self.assertIn(r['z'],opts)
            winner=u['z']!=r['z'] and u['z'] in opts
            both=set(ir.candidates(u['mark']))&set(ir.candidates(u['out']))
            self.assertEqual(v['twin'],winner)
            self.assertEqual(v['strong'],winner and r['local'] and both=={u['z']})
            if winner:
                ambiguous.append(k)
            if v['strong']:
                strong.append(k)
        self.assertEqual(sorted(ambiguous),['07-KB','17-KA'])
        self.assertEqual(strong,['07-KB'])

    def test_no_actual_change(self):
        x,y=examples()
        z=fabricated(w.wave(3,w.handover(3,y)),best)
        q=b.gather(x,y,z)
        self.assertTrue(all(not row['different'] and not row['twin'] and not row['strong'] for row in q['rows']))
        self.assertTrue(b.files(x,y,z))
