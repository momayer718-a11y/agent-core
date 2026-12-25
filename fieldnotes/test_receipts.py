from unittest import TestCase
from loam import world
from . import receipts as r


class Counts(TestCase):
    def test_export_only_well_typed_and_complete(self):
        n=544
        a=dict(host=dict(assigned=n,returned=n,peak=3,dispatch_order_mismatches=0,resumes=0,roster_reads=50),
               checked=n,second=n,public=n,exceptions={},models=dict.fromkeys(world.MODELS,n//4),
               totals=dict(matched=1500,actions=1500,commands=1501,errors=1,failed_quote=1),
               technical={'04-D1':dict(errors=1,failed_quote=1,turns=1)},turn_overlap=[],
               unrelated='observer information')
        v=r.select('loam',a)
        self.assertNotIn('observer information',str(v))
        self.assertIn('[04-D1]',r.describe('loam',v))
        for field in [dict(exceptions={'04-D1':['pending']}),dict(checked=543),
                      dict(technical={'fake':{'turns':1}}),dict(totals=dict(a['totals'],unknown=1)),
                      dict(totals=dict(a['totals'],commands='a')),dict(technical={})]:
            with self.assertRaises(ValueError):
                r.select('loam',dict(a,**field))

        wrong = dict(a, technical={'09-S3':dict(errors=1,failed_target=1,turns=1)},
                     totals=dict(matched=1500, actions=1500, commands=1501, errors=1, failed_target=1))
        md=r.describe('loam',r.select('loam',wrong))
        self.assertIn('越界尝试',md)
        rows=[line for line in md.splitlines() if line.startswith(('| 访问 |','| [09-S3]'))]
        self.assertEqual([row.count('|') for row in rows],[11,11])
