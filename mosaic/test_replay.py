"""Disposable fixtures. The replay tests have no connection to the study archive."""
from contextlib import closing, redirect_stdout
from fractions import Fraction
from io import StringIO
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from . import continuity, cut, drift, fog, host, partial, rename, repeat, tide, verify


class Interpretation(TestCase):
    def test_calibration_uses_only_uncontested_marks(self):
        for i in drift.ISLES:
            c = drift.land(i)
            x, y, merged = (c.labels[k] for k in 'XYM')
            consensus = [j for j in range(8) if x[j] == y[j]]
            twin_sites = [j for j in range(8) if x[j] != y[j]]
            def check(z, verdict):
                for sign in (1, -1):
                    self.assertEqual(continuity.twin_scores(c, [sign*v for v in z]), [verdict]*2)
            check(merged, 'as marked')
            check(x, 'together')
            check(y, 'together')
            check([-v if j in twin_sites else v for j, v in enumerate(merged)], 'reversed')
            check([-v if j in consensus[:2] else v for j, v in enumerate(merged)], 'undirected')

    def test_omit_perfect_decoys_before_assignment(self):
        # First row equals a wrong history, second the true history.
        # The last row always earns 1/3. An exclusion depending on the
        # diagonal would leave 2 observations and corrupt the null.
        mat = [[8, 10, 16], [12, 16, 10], [10, 10, 10]]
        self.assertEqual(partial.omit_equal([mat]), (Fraction(1, 3), 1, 1))
        self.assertEqual(partial.omit_equal([[[16]*3]*3]), (0, 0, 1))
        m = [[16, 8, 8], [8, 12, 8], [8, 8, 14]]
        self.assertEqual(partial.omit_equal([m]), (2, 2, Fraction(1, 6)))


def plans(root):
    src = Path(__file__).parent
    dest = root/'private/plans'
    dest.mkdir(parents=True)
    for row in (src/'frozen.sha256').read_text().splitlines():
        name = row.split()[1]
        if not name.startswith('entry-'):
            (dest/name).write_bytes((src/name).read_bytes())
    (root/'private/results').mkdir()
    (root/'gate').mkdir()


def seed_fixture(folder, parents=None):
    # Simple deterministic choices are only for exercising the database
    # plumbing. Induce the necessary inversion for the conditional branch.
    with closing(host.open_db(folder, True)) as db, db:
        db.row_factory = sqlite3.Row
        for row in db.execute('SELECT * FROM decisions WHERE result IS NULL').fetchall():
            panel = json.loads(row['input'])
            n = 16 if 'ash' in panel else 8
            values = list(range(1, n+1))
            if parents is not None and row['island'] == rename.ORIGIN and row['arm'] in 'yu':
                i = rename.ORIGIN
                coast = tide.coast(i, parents)
                target = coast.want if row['arm'] == 'y' else -coast.want
                values = [j for j, p in enumerate(host.addresses(i, 3), 1) if coast.truth['y'][p] == target]
            args = list(map(str, values))
            db.execute('UPDATE decisions SET args=?,result=? WHERE lane=?',
                       (json.dumps(args), json.dumps(host.submit(panel, args)), row['lane']))


class Replay(TestCase):
    def test_full_pipeline_and_corruption(self):
        with TemporaryDirectory() as temp, redirect_stdout(StringIO()):
            root = Path(temp).resolve()
            plans(root)
            def batch(module, directory, roster, *args, inversion=None):
                path = root/directory
                with (root/'private/results'/roster).open('x') as stream, redirect_stdout(stream):
                    module.prepare(path, *args)
                seed_fixture(path, inversion)
                module.retire(path, *args)
            for g in range(3):
                batch(host, '', f'roster{g}', g)
            p = host.audit(root)
            batch(cut, 'cut', 'cut-roster', p)
            batch(repeat, 'repeat', 'repeat-roster')
            batch(tide, 'tide', 'tide3-roster', p, 3, inversion=p)
            batch(tide, 'tide', 'tide4-roster', p, 4)
            q = tide.read(root/'tide', p)
            batch(fog, 'fog', 'fog-roster', p, q)
            batch(rename, 'rename', 'rename-roster', p, q)
            for s in range(2):
                batch(drift, 'drift', f'drift{s}-roster', s)
            verify.verify(root)
            continuity.report(root)
            partial.report(root)
            gate = next((root/'drift/private/closed-1').iterdir())
            old = gate.read_bytes()
            gate.write_bytes(old + b' ')
            with self.assertRaisesRegex(ValueError, 'drift script'):
                verify.inventory(root)
            gate.write_bytes(old)
            snapshot = root/'private/plans/TRACE.md'
            snapshot.write_text('different study')
            with self.assertRaisesRegex(ValueError, 'source snapshots'):
                verify.inventory(root)
