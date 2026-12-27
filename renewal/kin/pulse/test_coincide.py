from collections import Counter
from itertools import product, combinations
import json
import unittest

from . import catalog_check, coincide, draw, unbundled as u
from .surface import dump


class Witness(unittest.TestCase):
    def test_manual_counterexample(self):
        d=coincide.example()
        self.assertEqual(dump(d)+'\n',(draw.HERE/'coincide.json').read_text())
        for side in ('left','right'):
            grid=d['grids'][side]
            table=grid['table']
            self.assertEqual(sum(map(sum,table)),40320)
            self.assertEqual(grid['points'],sum(map(max,table)))
            spec,trial=draw.cases()[8]
            # Start with machine-to-socket rather than socket-to-machine permutations.
            tests=catalog_check.edge_columns(spec[-1])
            scores=list(map(sum,zip(*(tests[tuple(sorted(edge))] for edge in trial[side]),strict=True)))
            joints=Counter(zip(scores,(scores[i] for i in catalog_check.permuted()[1]['06']),strict=True))
            self.assertEqual([[joints[i,j] for j in grid['values']] for i in grid['values']],table)
        for r in d['witness']:
            grid=d['grids']['left' if r['side']=='L' else 'right']
            self.assertEqual(r['points'],sum(row[draw.NAMES.index(c)]
                             for row,c in zip(grid['table'],r['path'],strict=True)))
        pairs=list(combinations(d['witness'],2))
        self.assertEqual(len(pairs),45)
        self.assertEqual(sum((a['original']==b['original'])!=(a['side']==b['side'])
                             for a,b in pairs),24)

    def test_all_discovery_ties(self):
        source=json.loads((draw.HERE/'catalog.json').read_text())['directory'][20]
        job=source['moves']['25']
        variants=list(product(job['left'],job['right']))
        self.assertEqual(len(variants),2)
        for scenario in product(variants,repeat=5):
            d=u.metric([shape for item in scenario for shape in item])
            self.assertEqual(u.raw(d)['free']['winners'],['01'*5])
