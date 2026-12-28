"""Pure fixtures. No live or historical runs are required."""
import ast,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from . import environments as e,consistency,crosscheck,opening,verify,surface,geometry,signals,blind,criteria
from . import extract,flag,sensitivity,permission


class Controls(unittest.TestCase):
    def setUp(self):
        self.views={(i,a):e.visit(i,a)[0] for arms,n in e.PHASES for i in range(n) for a in arms}
        self.data=[]
        for item in e.schedule():
            i,a=item['seed'],item['arm']
            v=self.views[i,a]
            first=surface.show(v)
            key=e.visit(i,a)[1]
            self.data.append(dict(item,view=e.digest(v),key=key,first=e.digest(first),
                                  ops=[(['see'],first,'see'),(['end'],'已封存','empty')]))

    def test_openings(self):
        summary=consistency.design(self.data,self.views)
        self.assertEqual(summary,dict(common_inputs=180,distinct_openings=142,decoded_signal=100,
                                      geometry=80,identical_question_pairs=20))
        with self.assertRaises(ValueError):
            consistency.design(self.data[:-1],self.views)
        self.data[0]['ops'][0]=(['see'],'extra','see')
        with self.assertRaises(ValueError):
            consistency.design(self.data,self.views)

    def test_same_and_different_first_choices(self):
        r=opening.report(self.data)
        self.assertEqual(r['A']['pairs']['same_table']['same_active'],0)
        self.assertEqual(r['C']['pairs']['same_model']['both_leave'],760)
        self.assertEqual(r['A']['pairs']['different']['both_leave'],2280)
        for t in self.data:
            if t['arm']=='A':
                args=['sense','1']
                if t['seed']%2:
                    args.extend(e.KEYS+'t')
                t['ops'].insert(1,(args,'','sense'))
        r=opening.report(self.data)
        self.assertEqual(r['A']['pairs']['same_table']['same_active'],120)
        self.assertEqual(r['A']['pairs']['same_model']['both_leave'],0)
        self.assertEqual(r['A']['pairs']['different']['same_active'],2280)
        self.assertEqual(r['A']['modal'][e.MODELS[0]]['peak'],20)
        self.assertEqual(r['C']['modal'][e.MODELS[0]]['peak'],0)

    def test_wrong_channel(self):
        row=next(r for r in self.data if r['arm']=='T')
        panel=self.views[row['seed'],'T']['screen']
        wrong=dict(row['key'],pair='')
        with self.assertRaises(ValueError):
            consistency.invert(panel,'T',wrong)

    def test_second_screen_reader(self):
        readings=[]
        scores={}
        for r in self.data:
            n,a=r['seed'],r['arm']
            if a in 'ABCD':
                v=self.views[n,a]
                tree=criteria.parse('any(2*(abs(x-u)+a)<=p)')
                expr=ast.unparse(criteria.Change(r['key']['roles']).visit(tree))
                if a not in 'AB':
                    expr=expr.replace('<=','<')
                args=['calc',expr]
                kind,msg,_=surface.step(v,args)
                self.assertEqual(kind,'calc')
                r['ops'].insert(1,(args,msg,kind))
                r['answer']=dict(mode='empty')
                scores[r['name']]=geometry.outcome(r)['role']
            else:
                r['answer']=dict(mode='empty')
                pair=r['key']['display'][int(a=='R')]
                annotation=blind.unpack(r,'N','') if a in 'Z-' else blind.unpack(r,'C12',pair)
                readings.append(signals.score(r,annotation))
        g=geometry.report(self.data)
        s=dict(cases=readings,**signals.evaluate(readings))
        result=crosscheck.audit(self.data,g,s,scores)
        self.assertEqual(result['agreements'],720)
        self.assertEqual(result['hits'],dict(A=80,B=80,C=0,D=0,Z=0,L=80,R=80,T=80,**{'+':40,'-':0}))
        flag_results=flag.report(self.data)
        cells=extract.evidence(self.data,{'signal':s,'geometry':g,'flag':flag_results})
        self.assertEqual(len(cells['+']),10)
        self.assertEqual(len(cells['T']),20)
        self.assertEqual(cells['C'][2]['seen'],[[2,0,0]]*4)
        self.assertEqual(cells['B'][2]['seen'],[[2,1,0]]*4)
        self.assertTrue(all(len(bits)==32 for label,bits in cells['T'][0]['bits']))
        self.assertEqual(cells['T'][0]['seen'][0][2],cells['T'][0]['pair'])
        notice=permission.compare(self.data,readings,588)
        self.assertEqual(notice['by_period']['original']['totals']['all']['visits'],268)
        self.assertEqual(notice['by_period']['clarified']['totals']['all']['visits'],52)
        self.assertEqual(notice['by_period']['explicit']['totals']['all']['visits'],80)
        self.assertEqual(notice['question_comparisons']['+ same']['n'],1)
        self.assertEqual(notice['question_comparisons']['- same']['n'],3)
        self.assertEqual(notice['question_comparisons']['+ all']['n'],40)
        self.assertEqual(notice['question_comparisons']['- all']['n'],40)
        scores[self.data[0]['name']]^=1
        with self.assertRaises(ValueError):
            crosscheck.audit(self.data,g,s,scores)

    def test_drop_only_paired_technical_failures(self):
        for r in self.data:
            r['answer']=dict(mode='empty')
        issues={self.data[0]['name']:{'retried':1},self.data[320]['name']:{'errors':1}}
        result=sensitivity.report(self.data,issues)
        self.assertEqual(sum(result['issues'].values()),1)
        g=result['groups']
        self.assertEqual(g['full']['summary']['pairs'],160)
        self.assertEqual(g['no_followup']['summary']['pairs'],159)
        self.assertEqual(g['no_followup_seed']['summary']['pairs'],152)
        self.assertEqual(g['no_app_exception']['complete_seeds'],19)
        self.assertEqual(g['drop '+e.MODELS[2]]['summary']['pairs'],120)

    def test_lock(self):
        with TemporaryDirectory() as s:
            root=Path(s)
            f=root/'e'
            f.write_bytes(b'12')
            rec=e.digest(f.read_bytes())+'  e\n'
            m=root/'MANIFEST'
            m.write_text(rec)
            self.assertEqual(verify.confirm(root,m),{'e':e.digest(b'12')})
            m.write_text(rec+rec)
            with self.assertRaises(ValueError):
                verify.confirm(root,m)
            m.write_text(rec)
            f.write_bytes(b'other')
            with self.assertRaises(ValueError):
                verify.confirm(root,m)
