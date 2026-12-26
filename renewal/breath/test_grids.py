"""Check the printed maps independently on an isolated mixed-action fixture."""
from pathlib import Path
import tempfile
import unittest

from . import common, grids, pages, metrics as m, release, tables
from .test_evidence import synthetics


class MapTest(unittest.TestCase):
    def test_read_grids_with_and_without_corruption(self):
        def choose(c):
            return ['x<5','x>5','y%2','y<3','x==9 or y==9',None][
                (c['block']+c['gen']+sum(map(ord,c['tags'][0])))%6]
        history=synthetics(choose)
        summary,background=m.report(history),common.report(history)
        self.assertIn('开格',tables.comparison(summary))
        self.assertIn('新',tables.trajectory(summary))
        self.assertIn('五行',tables.rows_report(history))
        self.assertIn('实际',release.illustrate.trajectory_figure(history))
        with tempfile.TemporaryDirectory() as folder:
            tmp=Path(folder)
            for key,z in history.items():
                (tmp/f'{key}.md').write_text(pages.page(z))
            data=grids.extract(tmp)
            self.assertEqual(grids.check(*data,summary,background),len(history))
            background['4']['action']['pooled']['rank']+=1
            with self.assertRaisesRegex(ValueError,'five rows'):
                grids.check(*data,summary,background)
            summary['blocks'][1]['contrasts']['swap']['action']['d']+=1
            with self.assertRaisesRegex(ValueError,'swap'):
                grids.check(*data,summary,background)

    def test_do_not_substitute_highest_trial(self):
        h=synthetics()
        k=next(iter(h))
        h[k]['tests']=[dict(picks=list(range(70)),n=8),dict(picks=list(range(71)),n=12)]
        self.assertEqual(release.lower_choices(h),{k:dict(known=8,actual=0)})
        self.assertIsNone(h[k]['info']['end'])
