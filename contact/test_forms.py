from collections import Counter
from contextlib import redirect_stdout
from itertools import product
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import forms, host, port
from .test_contact import fill,histories


class FormChecks(unittest.TestCase):
    def test_exact_match_only(self):
        labels=tuple(''.join(v) for v in product('01',repeat=4))
        self.assertEqual(len(list(forms.language())),224)
        library=forms.vocabulary(labels)
        self.assertEqual(Counter(map(len,library.values())),{1:8,2:12,3:96})
        for picked,code in library.items():
            self.assertEqual(forms.infer(labels,reversed(picked)),code)
            self.assertEqual(port.output(code,labels),list(picked))
        self.assertIsNone(forms.infer(labels,[1,2,3,4,5,6,7,16]))

    def test_absence_and_replay(self):
        for idle in (False,True):
            with TemporaryDirectory() as tmp,redirect_stdout(StringIO()):
                root=Path(tmp).resolve()
                (root/'memory.json').write_text(port.dump(histories()))
                host.dispatch(root,start=True)
                fill(root,idle)
                data=forms.observe(root)
                total=data['groups']['all']
                self.assertEqual(total['n'],128)
                self.assertEqual(total['native_preserves'],0 if idle else 128)
                self.assertEqual(total['minimized_preserves'],total['native_preserves'])
