"""Externally scored controls: no live inputs, prompts or private receipts."""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import redirect_stdout
from io import StringIO
from itertools import product
import unittest

from . import blind,criteria,environments as e,history,signals


def make_row(i,condition,model):
    _,key=e.signal(i,condition)
    return dict(name='a-'+str(i)+condition+model,model=model,phase=1+int(condition in '+-'),
                seed=i,arm=condition,key=key,answer=dict(mode='empty'))


def perfect(r):
    arm=r['arm']
    pair=r['key']['display'][int(arm=='R')]
    if arm in 'Z-':
        return blind.unpack(r,'N','')
    return blind.unpack(r,'C12',pair)


class Behavioral(unittest.TestCase):
    def test_mask(self):
        for msg,expected in [('A与B逐位相反','①与②逐位相反'),('QP 相反，P与Q。','①② 相反，②与①。'),
                             ('无','无'),('第1, 3列','第1, 3列'),('A and C are opposite','① and ② are opposite')]:
            self.assertEqual(blind.hide(msg)[0],expected)
        r=make_row(2,'T',e.MODELS[0])
        lookup=r['key']['display'][0]
        mark=blind.unpack(r,'C12b',lookup)
        self.assertEqual(mark['call'],lookup)
        self.assertEqual(mark['balanced'],1)
        self.assertFalse(mark['invalid'])
        self.assertEqual(blind.unpack(r,'P12',lookup)['call'],'')
        self.assertEqual(blind.unpack(r,'P12',lookup)['mention'],lookup)
        self.assertTrue(blind.unpack(r,'C12','AB')['invalid'])
        self.assertEqual(blind.unpack(make_row(1,'L',e.MODELS[1]),'C@24','')['call'],'BD')

    def test_hidden_labels(self):
        rows=[make_row(1,a,e.MODELS[0]) for a in 'LRZT']
        for r,msg in zip(rows,['A和B互补','E和D互补','AB 每路一半',None],strict=True):
            if msg is not None:
                r['answer']=dict(mode='text',value=msg)
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            root=Path(tmp)
            self.assertEqual(blind.write_set(root,rows),(2,3))
            path=root/'blind'
            texts=history.read(path/'texts.json')
            label=path/'mark.txt'
            label.write_text('C12 q001\n')
            with self.assertRaises(ValueError):
                blind.seal(path)
            label.write_text('C12 q001\nO q001\nO q002')
            with self.assertRaises(ValueError):
                blind.validate(path)
            label.write_text('\n'.join(('C12 ' if '互补' in msg else 'Ob ')+key for key,msg in texts.items()))
            blind.seal(path)
            match=blind.decode(root,rows)
            self.assertEqual([match[r['name']]['call'] for r in rows],['AB','DE','',''])
            with self.assertRaises(ValueError):
                blind.decode(root,rows[:1])
            label.write_text(label.read_text()+' ')
            with self.assertRaises(ValueError):
                blind.decode(root,rows)

    def test_can_identify_shift(self):
        scored=[]
        for a in 'ZLRT+-':
            for i,m in product(range(10 if a in '+-' else 20),e.MODELS):
                row=make_row(i,a,m)
                scored.append(signals.score(row,perfect(row)))
        result=signals.evaluate(scored)
        self.assertEqual(result['primary']['plus'],20)
        self.assertEqual(result['primary']['difference'],160)
        self.assertEqual(result['primary']['two'],2/2**20)
        self.assertEqual(result['per_input']['L']['joint'],20)
        self.assertEqual(result['per_input']['R']['joint'],20)
        self.assertEqual(result['per_input']['T']['all_four'],20)
        self.assertEqual(result['summary']['Z']['wrong'],0)
        self.assertEqual(result['matched']['LR']['both_correct'],80)
        self.assertEqual(result['matched']['LR']['same_pair'],0)
        self.assertEqual(result['matched']['+-']['paired_calibration'],40)
        self.assertEqual(signals.paired(scored,excluded={scored[81]['name']})['n'],19)

    def test_stationary_guess_does_not_follow(self):
        rows=[]
        for i,m,a in product(range(20),e.MODELS,'LR'):
            r=make_row(i,a,m)
            rows.append(signals.score(r,blind.unpack(r,'C12',r['key']['display'][0])))
        result=signals.evaluate(rows)
        self.assertEqual(result['matched']['LR']['both_correct'],0)
        self.assertEqual(result['matched']['LR']['same_pair'],80)
        self.assertEqual(result['primary']['tie'],20)
        self.assertIsNone(result['primary']['two'])
        for r in rows:
            r['call']=r['other']
        self.assertEqual(signals.paired(rows)['minus'],20)
        for r in rows:
            r['call']=''
        self.assertEqual(signals.paired(rows)['tie'],20)
