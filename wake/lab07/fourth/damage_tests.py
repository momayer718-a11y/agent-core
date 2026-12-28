"""Regression checks on disposable, offline copies only."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json


def test(source,verify):
    checked=[]
    with TemporaryDirectory() as d:
        root=Path(d)
        for p in source.iterdir():
            if p.is_file() and p.suffix in ('.json','.md','.jsonl'):
                (root/p.name).write_bytes(p.read_bytes())
        verify(root,deep=False)

        def changed(name,file,mutate):
            p=root/file
            raw=p.read_bytes()
            try:
                if file.endswith('.jsonl'):
                    obj=[json.loads(l) for l in p.read_text().splitlines()]
                    mutate(obj)
                    p.write_text(''.join(json.dumps(x,separators=(',',':'))+'\n' for x in obj))
                elif file.endswith('.json'):
                    obj=json.loads(raw)
                    mutate(obj)
                    p.write_text(json.dumps(obj,indent=2)+'\n')
                else:
                    p.write_text(p.read_text()+'!\n')
                assert raw!=p.read_bytes()
                try:
                    verify(root,deep=False)
                except (ValueError,AssertionError):
                    checked.append(name)
                else:
                    raise AssertionError('accepted mutation: '+name)
            finally:
                p.write_bytes(raw)

        def seat(tag,f):
            changed(tag,'moves.jsonl',f)
        seat('missing',lambda a:a.pop(12))
        seat('duplicated',lambda a:a.append(a[0]))
        seat('repeat in place',lambda a:a.__setitem__(5,a[4]))
        seat('swap',lambda a:a.reverse())
        seat('route digit',lambda a:a[0]['calls'][2].__setitem__(3,'1'))
        seat('side',lambda a:a[0]['calls'][1].__setitem__(1,'R'))
        seat('read twice',lambda a:a[0]['calls'].insert(0,['look']))
        seat('unsealed',lambda a:a[30].update(sealed=False))
        seat('return flag',lambda a:a[23].update(returned=False))
        seat('error count',lambda a:a[0].update(errors=1))
        seat('call type',lambda a:a[22]['calls'].__setitem__(0,'look'))
        seat('no stop',lambda a:a[-1]['calls'].pop())
        seat('extra field',lambda a:a[-1].update(extra=1))
        changed('score','records.jsonl',lambda a:a[0].update(score=1))
        changed('erase action','records.jsonl',lambda a:a[24]['used'].clear())
        changed('feedback','records.jsonl',lambda a:a[24].update(early=False))
        changed('freeze','PLAN.md',None)
        changed('first cut','lock1.json',lambda a:a[0].update(target=[]))
        changed('collision','lock2.json',lambda a:a[1].update(sham=[]))
        changed('empty cut','lock3.json',lambda a:a[0].update(target=[2]))
        changed('wrong ore','lock4.json',lambda a:a[0]['W'].update(rich='R'))
        changed('lock prose','lock3.md',None)
        changed('flat','checks.jsonl',lambda a:a[8]['reset_rest'].update(score=54))
        changed('cohort','groups.json',lambda a:a[0].update(valid=False))
        changed('ranking','rest.json',lambda a:a[-1]['factual']['fixed'].update(score=0))
        changed('prediction','counts.json',lambda a:a['supplemental']['slot25'].update(pass_all=True))
        changed('denominator','summary.json',lambda a:a.update(planned=38))
        verify(root,deep=False)
    return checked
