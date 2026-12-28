"""Tests on disposable synthetic inputs only. No live records or model calls."""
from collections import Counter
from contextlib import redirect_stdout
import copy
from io import StringIO
from math import comb
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from .age import conditional
from .blind import null, score
from .exact import enumerate_maps, estimate
from .eye import validate
from .measure import Board, decode, reconstruct
from .replay import feed, masked, mirror, sample
from .series import entries, retire, seed, setup
from .teeth import evolve
from .weather import pair_score, time_tests


class Environment(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.door = self.base / "door"
        self.private = self.base / "private"
        self.door.mkdir()
        self.private.mkdir()

    def call(self, lane, *args):
        return subprocess.check_output([sys.executable, "-B", self.door / lane, *args],
                                       text=True).strip()

    def test_open_bite_split_retire(self):
        import random
        a, b, c = entries(1)
        with redirect_stdout(StringIO()):
            setup(self.base, 1, "first")
            with self.assertRaises(ValueError):
                setup(self.base, 1, "pair")
        self.assertNotIn('A', self.call(a, 'see'))
        colors = list("AB"*12)
        random.Random(seed(1, "map")).shuffle(colors)
        self.assertEqual(self.call(a, 'bite', '1', '3'), colors[0])
        self.assertEqual(self.call(a, 'bite', '1', '3'), 'invalid')
        self.assertIn('1 oo.o', self.call(a, 'see'))
        with redirect_stdout(StringIO()):
            retire(self.base, a)
            setup(self.base, 1, "pair")
        self.assertFalse((self.door/a).exists())
        self.assertIn('1 oo.o', self.call(b, 'see'))
        self.assertEqual(self.call(c, 'see').count('oo.o'), 1)
        with sqlite3.connect(self.private/'events.db') as db:
            start = (''.join(colors), ['oooo']*24)
            life, _ = reconstruct(db, a, start, '-', 'A', 20, seed(1, "map"))
            self.assertEqual(life.moves, 1)
            db.execute("UPDATE log SET state='{}' WHERE rowid=2")
            with self.assertRaises(ValueError):
                reconstruct(db, a, start, '-', 'A', 20, seed(1, "map"))

    def test_picture_seals_once(self):
        import json
        shutil.copyfile(Path(__file__).with_name('eye.py'), self.door/'reader')
        with sqlite3.connect(self.private/"pictures.sqlite") as db:
            db.execute('CREATE TABLE frames(lane PRIMARY KEY,picture,answer)')
            db.execute('INSERT INTO frames VALUES(?,?,NULL)',('reader',json.dumps(['oooo']*24)))
        args = list('12345678')
        self.assertTrue(self.call('reader','see').endswith('open'))
        self.assertEqual(self.call('reader','pick',*list('12345671')), 'invalid')
        self.assertEqual(self.call('reader','pick',*args), 'sealed')
        self.assertEqual(self.call('reader','pick',*args[::-1]), 'closed')
        self.assertTrue(self.call('reader','see').endswith('sealed'))
        with sqlite3.connect(self.private/"pictures.sqlite") as db:
            answer = db.execute('SELECT answer FROM frames').fetchone()[0]
            self.assertEqual(json.loads(answer),list(range(1,9)))

    def test_invalid_actions_do_not_change_state(self):
        s = dict(colors=list('AB'*12), holes=[list('oooo') for _ in range(24)],
                 mode='A', left=1, score=0, calls={})
        before = copy.deepcopy(s)
        for act in [['bite','0','1'], ['guess','1','A'], ['bite','24','5']]:
            with self.assertRaises(ValueError):
                evolve(s,act)
            self.assertEqual(s,before)
        self.assertEqual(evolve(s,['bite','1','1']),'A')
        with self.assertRaises(ValueError):
            evolve(s,['bite','2','1'])
        self.assertEqual(s['score'],1)


class Measurements(unittest.TestCase):
    def test_null_weights(self):
        one = null(1)
        self.assertEqual(one.total(),comb(24,12))
        self.assertEqual(sum(k*v for k,v in one.items()),2*one.total())
        self.assertEqual(null(12).total(),comb(24,12)**12)
        self.assertEqual(score('AABBABBA'),4)
        self.assertEqual(score('ABBAAABB'),0)

    def test_conditional_weights(self):
        p = list(range(1,9))
        self.assertEqual(conditional(['....']*24,'AB'*12,p),null(1))
        self.assertEqual(conditional(['....']*12+['oooo']*12,'A'*12+'B'*12,p),{2:1})
        with self.assertRaises(ValueError):
            validate([1,2,3,4,5,6,7,25])

    def test_decoder_holds_out_the_board(self):
        b = Board('AB'*12, (0,1)*12)
        self.assertEqual(decode([b])[0],0.5)
        self.assertEqual(decode([b,b])[0],1)
        self.assertEqual(decode([b,mirror(b)])[0],0)
        self.assertEqual(decode([b,mirror(b)])[1],0)

    def test_matching_and_complement(self):
        for i in range(100):
            b, shuffled, _, order = sample(i)
            self.assertEqual(sorted(b.gaps),sorted(shuffled.gaps))
            self.assertEqual(b.colors,shuffled.colors)
            self.assertAlmostEqual(masked(b)+masked(mirror(b)),1)
            after, points = feed(b,'B',12,True,order)
            self.assertEqual(feed(mirror(b),'A',12,True,order),(mirror(after),points))
            self.assertEqual(pair_score(after,b.gaps,order),
                             pair_score(mirror(after),b.gaps,order))
            self.assertLessEqual(sum(after.gaps)-sum(b.gaps),12)
            self.assertTrue(all(g!=1 or c=='B' for g,c in zip(b.gaps,b.colors)))

    def test_trace_matches_clock(self):
        import random
        for i in range(50):
            board, _, _, order = sample(i)
            bare = Board(board.colors,(0,)*24)
            nxt, _ = feed(board,'B',12,True,order)
            res = time_tests(bare,board,nxt,nxt,range(24),order,order,random.Random(i))
            self.assertEqual(res['shift0'],pair_score(nxt,board.gaps,order))
            self.assertEqual(res['shift12'],res['no_age'])

    def test_exact_balanced_space(self):
        self.assertEqual(enumerate_maps(1,False),
                         {(0,1):comb(23,11),(1,0):comb(23,12)})
        found,n,p = estimate(enumerate_maps())
        self.assertEqual(n,comb(24,12))
        self.assertEqual(n-found,comb(19,7))
        self.assertEqual(p,1)
        self.assertLess(estimate(enumerate_maps(20,False))[2],1)


if __name__ == '__main__':
    unittest.main()
