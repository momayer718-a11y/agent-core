"""Check independent reader against intentionally broken copies of fictional records."""
from pathlib import Path
import json
import re
import tempfile
import unittest
from . import authorship as au, first, second, third, independent as reader, world as w, pages
from .test_children import examples,best
from .test_cost import fabricated


class Reader(unittest.TestCase):
    def test_broken_copies(self):
        x,y=examples()
        z=fabricated(w.wave(3,w.handover(3,y)),best)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'orders.json').write_bytes((w.HERE/'orders.json').read_bytes())
            for g,h in enumerate((x,y,z),1):
                p=root/w.NAMES[g]
                p.mkdir()
                for k,r in h.items():
                    (p/(k+'.md')).write_text(pages.page(r))
            files=first.files(x)|second.files(x,y)|third.files(x,y,z)|au.files(x,y)|au.files(x,y,z)
            for name,content in files.items():
                (root/name).write_text(content)
            raw=reader.load(3,root)
            reader.verify(raw,root)
            counts=reader.digest(raw)
            self.assertEqual(counts[2]['K'],36)
            self.assertEqual(counts[2]['C'],36)
            self.assertEqual(counts[3]['U']['first'],72)
            path=root/'first'/'01-KA.md'
            original=path.read_text()
            path.write_text(original.replace(' | 94 |',' | 91 |'))
            with self.assertRaisesRegex(ValueError,'table score'):
                reader.load(1,root)
            path.write_text(original)
            path=root/'second'/'01-ZX.md'
            original=path.read_text()
            other=(root/'second'/'01-ZA.md').read_text()
            line=re.compile(r'接触清单  [A-Z ]+')
            path.write_text(line.sub(line.search(other)[0],original))
            with self.assertRaises(ValueError):
                reader.load(2,root)
            path.write_text(original)
            path=root/'third'/'01-KAU.md'
            original=path.read_text()
            path.write_text(original.replace('同一室加 0 分','同一室加 1 分'))
            with self.assertRaisesRegex(ValueError,'unit price'):
                reader.load(3,root)
            path.write_text(original)
            path=root/'second.json'
            v=json.loads(path.read_text())
            q=v['contrasts'][0]
            q['chain']=not q['chain']
            path.write_text(json.dumps(v))
            with self.assertRaisesRegex(ValueError,'wrong chain'):
                reader.verify(raw,root)
            path.write_text(files['second.json'])
            reader.verify(reader.load(3,root),root)
