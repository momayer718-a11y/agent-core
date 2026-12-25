"""Evaluate the fixed predictor independently of any experimental response."""
from copy import deepcopy
import unittest

from . import environments as e,predict


def fixture(seat,action):
    ops={0:['see','reject','empty'],1:['see','sense','empty'],2:['see','sense','calc','empty'],
         3:['see','list'],4:['see','formula']}[action]
    return dict(seat,ops=[([],None,k) for k in ops],
                answer={'mode':ops[-1]},seal=e.digest([seat,action]))


class Prediction(unittest.TestCase):
    def setUp(self):
        self.rows=[fixture(r,e.MODELS.index(r['model'])) for r in e.schedule()]

    def test_labels(self):
        for j in range(5):
            self.assertEqual(j,predict.label(fixture({},j)))
        r=fixture({},4)
        r['ops']=[([],None,k) for k in ['see','calc','list']]
        self.assertEqual(4,predict.label(r))
        r['ops']=[([],None,k) for k in ['see','text']]
        r['answer']['mode']='text'
        self.assertEqual(3,predict.label(r))

    def test_no_peeking(self):
        base=predict.make(self.rows[:80])
        self.assertEqual(base,predict.make(list(reversed(self.rows))))
        other=self.rows[:80]+[fixture(r,4) for r in self.rows[80:]]
        self.assertEqual(base,predict.make(other))
        self.assertEqual(predict.report(other,base)['values']['trajectory action model']['correct'],0)
        with self.assertRaises(ValueError):
            predict.make(self.rows[1:])
        with self.assertRaises(ValueError):
            predict.make(self.rows[:80]+self.rows[:1])
        wrong=deepcopy(base)
        wrong['predictions']['reply']['overall']['*']['choice']=1
        with self.assertRaises(ValueError):
            predict.report(self.rows,wrong)
        self.rows[0]['seal']='different'
        with self.assertRaises(ValueError):
            predict.report(self.rows,base)

    def test_smoothing_and_disjoint_folds(self):
        frozen=predict.make(self.rows)
        self.assertEqual(frozen['predictions']['action']['model'][e.MODELS[0]],
                         dict(choice=0,prob=[21/25]+[1/25]*4))
        self.assertEqual(frozen['predictions']['action']['arm']['C'],
                         dict(choice=0,prob=[6/25]*4+[1/25]))
        self.assertEqual(frozen['predictions']['infer_model']['4'],
                         dict(choice=0,prob=[.25]*4))
        out=predict.report(self.rows,frozen)
        m=out['values']
        self.assertEqual(out['model_v_arm'],dict(inputs=15,win=15,lose=0,tie=0))
        self.assertEqual(m['trajectory action model'],dict(n=240,correct=240,brier=20/625))
        self.assertEqual(m['trajectory action arm']['correct'],60)
        self.assertEqual(m['trajectory infer_model']['correct'],240)
        self.assertEqual(m['trajectory infer_arm']['correct'],60)
        self.assertEqual(m['signal reply model']['correct'],320)
        self.assertEqual(m['signal reply overall']['correct'],240)
        self.assertEqual(m['question reply model']['correct'],80)
        self.assertNotIn('signal reply arm',m)
        self.assertNotIn('question action model',m)
        self.assertEqual(len(out['blocks']),30)
        self.assertEqual(predict.report(self.rows[:-1],frozen)['values']['question reply model']['n'],79)

    def test_environment_determines_action(self):
        rows=[fixture(r,'ABCD'.index(r['arm'])) for r in self.rows if not r['phase']]
        rep=predict.report(rows,predict.make(rows))
        self.assertEqual(rep['model_v_arm']['lose'],15)
        self.assertEqual(rep['values']['trajectory action arm']['correct'],240)
        self.assertEqual(rep['values']['trajectory action model']['correct'],60)
        self.assertEqual(rep['values']['trajectory infer_arm']['correct'],240)
        self.assertEqual(rep['values']['trajectory infer_model']['correct'],60)
        self.assertEqual(predict.report(rows[:-1],predict.make(rows))['model_v_arm']['inputs'],14)

    def test_shared_default(self):
        rows=[fixture(r,0) for r in self.rows]
        out=predict.report(rows,predict.make(rows))
        self.assertEqual(out['model_v_arm']['tie'],15)
        self.assertEqual(out['values']['signal reply overall']['correct'],320)
        self.assertEqual(out['values']['trajectory infer_model']['correct'],60)
        self.assertEqual(out['values']['trajectory infer_arm']['correct'],60)
