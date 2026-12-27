"""Check the extra reader against deliberately damaged copies in a disposable directory."""
import json
from pathlib import Path
import tempfile
import unittest
from . import world as w, reassign, yesterday, replication, independent as ir
from .test_yesterday import wrong
from .test_children import examples
from .test_cost import action,fabricated


class IndependentReplay(unittest.TestCase):
    def test_detects_corruption(self):
        x,y=examples(wrong)
        def choose(c):
            k=c['id'][:5]
            if c['task'][-1]=='U':
                return [],'01234'
            return [],action(c,w.decode(k,y[k]))
        z=fabricated(w.wave(3,w.handover(3,y)),choose)
        data={2:{},3:{}}
        for k,r in y.items():
            if k[3] in 'KC':
                b=int(k[:2])
                names=w.layout(b)['names'][2]
                m=ir.links([(names.index(i),names.index(j)) for i,j in r['view']['contacts']])
                data[2][k]=dict(z=ir.decode(w.decode(k,r)),value=r['answer']['score'],better=True,
                                mark=m,out=ir.links(w.outcome(b,r)))
        for k,r in z.items():
            data[3][k]=dict(z=ir.decode(w.decode(k,r)))
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            archives=dict(orders=w.parameters(),yesterday=yesterday.gather(y),
                          today=yesterday.gather(y,z),reassign=reassign.gather(x,y,z))
            def save(k):
                (folder/(k+'.json')).write_text(json.dumps(archives[k]))
            for k in archives:
                save(k)
            a=replication.main(data,folder)
            self.assertEqual((a['losses'],a['alternatives'],a['returns']['P'],a['distributions']),
                             (72,432,72,9))
            archives['reassign']['total']['contacts']['P-U']['actual']+=1
            save('reassign')
            with self.assertRaisesRegex(ValueError,'joint distribution'):
                replication.shuffled(data,folder)
            archives['yesterday']['rows'][0]['alternatives'][0]['held']=5
            save('yesterday')
            with self.assertRaisesRegex(ValueError,'counterfactual panel'):
                replication.mistakes(data,folder)
