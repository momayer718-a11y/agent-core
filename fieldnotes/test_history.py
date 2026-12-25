import unittest
from .history import extract


class History(unittest.TestCase):
    def test_one_commit_per_visit(self):
        first='@@visit@@'+'a'*40+' init\n\nA\tloam/live/README.md\n'
        page='@@visit@@'+'b'*40+' 实访 001/544 · 12-P1 · 读数\n\nA\tloam/live/12/P1.md\nM\tloam/live/README.md\n'
        self.assertEqual(extract('loam',first+page),[(1,'12-P1','b'*40)])
        for bad in (page,first+page+page,first+page.replace('001','002'),
                    first+page.replace('A\t','M\t'),first+page.replace('12/P1','12/D1'),
                    first+page+'M\tloam/live/11/S1.md\n',first+first+page):
            with self.assertRaises(ValueError):
                extract('loam',bad)
