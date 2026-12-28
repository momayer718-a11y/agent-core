"""Exercise all replay layers on synthetic active and inactive conditions."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import (display, host, orientation, port, reflex, repair, review, sensitivity, stability, trace,
               verify)
from .test_contact import fill, histories


class Integrity(unittest.TestCase):
    def test_closed_world(self):
        h=histories()
        for x in h:
            for k in ('T','F','Tf','Ff','Mf','Ts','Fs','Ms'):
                x[k]=x['M']
        with TemporaryDirectory() as tmp,redirect_stdout(StringIO()):
            run=Path(tmp).resolve()
            folder=run/'study'
            folder.mkdir()
            p=folder/'memory.json'
            p.write_text(port.dump(h))
            digest=sha256(p.read_bytes()).hexdigest()
            (run/'SEALED').write_text(f'{digest}  study/memory.json\n')
            host.dispatch(folder,start=True)
            for _ in range(4):
                fill(folder)
                host.dispatch(folder)
                if host.progress(folder)[1]:
                    break
            report=review.execute(run)
            self.assertEqual(report['forms']['groups']['all']['equivalent'],128)
            self.assertEqual(report['exchange']['patterns']['absent']['live'],0)
            self.assertEqual(report['cycles']['tools']['counts']['distinct'],16)
            view=display.display(folder)
            self.assertEqual(len(view),6)
            self.assertEqual(view['M'][5]['score'],report['raw']['B']['observed'])
            self.assertEqual(view['M'][5]['random'],report['raw']['B']['expected'])
            for frames in view.values():
                self.assertEqual(len(frames),8)
                for low,high in zip(frames,frames[1:]):
                    for key in ('first','second'):
                        self.assertTrue(all(a>=b for a,b in zip(low[key],high[key],strict=True)))
            check=sensitivity.report(folder)
            self.assertEqual(len(check['first']['leave_one_out']),16)
            self.assertEqual(check['parts']['score']['excess'],report['study']['primary']['excess'])
            self.assertEqual(check['first']['totals']['activated'],sum(view['M'][5]['first']))
            policies=reflex.report(folder)
            self.assertEqual(policies['continuation']['actual']['devices'],sum(view['M'][5]['second']))
            self.assertEqual(policies['continuation']['pass']['islands'],0)
            traces=trace.report(folder)
            errors=traces['sources']['M']['comparisons']
            self.assertEqual(errors['observed']['net'],view['M'][5]['score'])
            self.assertEqual(errors['observed']['c_count'],sum(view['M'][5]['second']))
            self.assertEqual(errors['observed']['path_error'],view['M'][5]['linked'])
            self.assertEqual(errors['observed']['path_true'],view['M'][5]['linkedTrue'])
            self.assertEqual(view['good'][5]['errors'],0)
            fixes=repair.report(folder)
            correction=fixes['totals']
            self.assertEqual(correction['actual']['B net'],view['M'][5]['score'])
            self.assertEqual(correction['actual']['C people'],sum(view['M'][5]['second']))
            self.assertEqual(correction['change']['erase B added'],0)
            history=verify.independent_history(folder)
            ideal=orientation.report(folder)
            verify.compare(report,view,traces,policies,fixes,check,history,{},dict(totals={}),ideal)
            normalized=stability.report(folder)
            self.assertEqual(normalized['matched']['pairs'],0)
            self.assertEqual(normalized['all']['moving_names_fixed_lamps wire'],
                             report['forms']['groups']['wire']['native_hits'])
            p.write_text('[]')
            with self.assertRaises(ValueError):
                review.execute(run)
