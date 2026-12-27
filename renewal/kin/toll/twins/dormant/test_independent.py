import json
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
from . import independent as i,world as w,pages
from .test_dormant import replay_fixture


class TestIndependent(unittest.TestCase):
    def test_all_stages(self):
        h=replay_fixture(lambda g,b,t:None if g==3 else w.start(b,t[1]))
        with TemporaryDirectory() as folder:
            p=Path(folder)
            for f in ('origins.json','orders.json'):
                (p/f).write_bytes((w.HERE/f).read_bytes())
            for name in w.NAMES.values():
                (p/name).mkdir()
            for k,r in h.items():
                path=p/w.NAMES[w.stage(r['case']['gen'])]/(k+'.md')
                path.write_text(pages.page(r))
            rows,stats=i.read(13,p)
            self.assertEqual(stats['visits'],924)
            self.assertEqual(stats['trials'],924)
            self.assertTrue(all(v['incoming'] is None for k,v in rows.items() if k.startswith('04')))
            self.assertTrue(all(v['incoming'] is None for k,v in rows.items() if k.endswith(('E','Z'))))
            self.assertEqual(len({v['out'] for k,v in rows.items() if k.startswith('03')}),1)
            path=p/'early'/'01-01-FX.md'
            original=path.read_text()
            for old,new in [('接线扣 0','接线扣 1'),('同区加 0','同区加 1'),
                            ('入口线  ','入口线  无 '),(' | 20 |',' | 19 |')]:
                self.assertIn(old,original)
                path.write_text(original.replace(old,new))
                with self.assertRaises(ValueError):
                    i.read(1,p)
                path.write_text(original)

    def test_normalization(self):
        names='ABCDEFGHJK'
        self.assertEqual(i.normalize('EDCBA',names),i.normalize('FGHJK',names))
        self.assertEqual(i.normalize('CA',names),'02')
        self.assertIsNone(i.normalize('NN',names))


if __name__=='__main__':
    unittest.main()
