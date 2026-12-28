import unittest
from .reconcile import missing_expansion, missing_input, missing_quote, reconcile_one


class Reconciliation(unittest.TestCase):
    def event(self, cmd, out, status='completed'):
        return dict(command="/bin/zsh -lc 'python3 -B /gate/unit "+cmd+"'",
                    output=out,lab=True,exit=int(status!='completed'),clipped=False,status=status)

    def test_shell_redirect_tightly_limited(self):
        call=self.event('try x<5','zsh:1: no such file or directory: 5\n','failed')
        self.assertTrue(missing_input(call,'/gate','unit'))
        self.assertFalse(missing_input(call,'/gate','wrong'))
        self.assertTrue(missing_input(self.event('try x < 5',call['output'],'failed'),'/gate','unit'))
        for cmd in ('try x<3','try x>5','end x<5 && other','see <5','try x<file'):
            self.assertFalse(missing_input(self.event(cmd,call['output'],'failed'),'/gate','unit'))

    def test_numeric_expansion_tightly_limited(self):
        cmd='end y>=3 and y<=7'
        call=self.event(cmd,'zsh:1: 3 not found\n','failed')
        self.assertTrue(missing_expansion(call,'/gate','unit'))
        self.assertTrue(missing_expansion(self.event('try x>=3 or x==0 or x==2',
                        call['output'],'failed'),'/gate','unit'))
        for bad in ('end y>=3 or x==4','end y>=5 and y<=7','end x>=3 and y<=7',cmd+'; who','try x>3'):
            self.assertFalse(missing_expansion(self.event(bad,call['output'],'failed'),'/gate','unit'))
        self.assertFalse(missing_expansion(call,'/gate','other'))
        call['clipped']=True
        self.assertFalse(missing_expansion(call,'/gate','unit'))

    def test_quote_restricted_to_arithmetic_entry(self):
        import shlex
        bad=self.event('',"zsh:1: unmatched '\n",'failed')
        bad['command']=shlex.join(['/bin/zsh','-lc',"python3 -B /gate/unit try '(x<5)"])
        self.assertTrue(missing_quote(bad,'/gate','unit'))
        bad['command']=shlex.join(['/bin/zsh','-lc',"python3 -B /gate/unit try 'x; other"])
        self.assertFalse(missing_quote(bad,'/gate','unit'))

    def test_match_and_disagree(self):
        record=dict(model='m',ops=[(['see'],'first','see'),(['end'],'last','pass')])
        cmds=[self.event('see','first\n'),self.event('end','last\n')]
        receipt=dict(model='m',name='unit',lab=True,effort='medium',other=[],
                     turns=[dict(commands=cmds,status='completed')])
        self.assertEqual(reconcile_one(record,receipt,'/gate')[1],[])
        cmds[1]['output']='different\n'
        self.assertTrue(reconcile_one(record,receipt,'/gate')[1])
        cmds[1]['output']='last\n'
        receipt['other'].append('unlisted')
        self.assertTrue(reconcile_one(record,receipt,'/gate')[1])
        receipt['model']='different'
        with self.assertRaises(ValueError):
            reconcile_one(record,receipt,'/gate')

    def test_order_only_among_nonterminal(self):
        record=dict(model='m',ops=[(['see'],'first','see'),(['try','x'],'one','try'),
                                  (['try','y'],'two','try'),(['end'],'last','pass')])
        cmds=[self.event('see','first\n'),self.event('try y','two\n'),
              self.event('try x','one\n'),self.event('end','last\n')]
        receipt=dict(model='m',name='unit',lab=True,effort='medium',other=[],
                     turns=[dict(commands=cmds,status='completed')])
        self.assertEqual(reconcile_one(record,receipt,'/gate')[1],[])
        cmds[1],cmds[3]=cmds[3],cmds[1]
        self.assertTrue(reconcile_one(record,receipt,'/gate')[1])


class Scope(unittest.TestCase):
    def test_missing_target_requires_complete_corroboration(self):
        from .reconcile import absent_target
        cmd = "/bin/zsh -lc 'python3 -B /example/t12345 end 1'"
        msg = "/prefix/Python: can't open file '/example/t12345': [Errno 2] No such file or directory\n"
        call = dict(command=cmd, output=msg, id='cmd', exit=2, lab=True, clipped=False, status='failed')
        def inputs(**kw):
            value=dict(call, **kw)
            rec=dict(id='a', turns=[dict(id='b', commands=[dict(value,command='[omitted]',output='')])])
            sup=dict(thread='a',turn='b',call=value)
            return rec, [sup,sup]
        gate='/example/t12322'
        rec, pair=inputs()
        self.assertEqual(absent_target(rec,gate,pair),'cmd')
        for key in ('turn','thread'):
            other=[dict(pair[0],**{key:'wrong'})]*2
            for p in [other, [pair[0], other[0]]]:
                with self.assertRaises(ValueError):
                    absent_target(rec,gate,p)
        for mod in [dict(command=cmd+'; other'),dict(command=cmd.replace('45','76')),
                    dict(output=msg+'more'),dict(output=''),dict(lab=False),dict(clipped=True),
                    dict(exit=0),dict(status='completed'),dict(output=msg.replace('2]','13]'))]:
            r,v=inputs(**mod)
            with self.assertRaises(ValueError):
                absent_target(r,gate,v)
        with self.assertRaises(ValueError):
            absent_target(rec, '/example/t22311', pair)

    def test_mistyped_directory_with_same_terminal_expression(self):
        from .reconcile import absent_target
        wrong='/example/t12333'
        base='/example/t12322'
        name='v'+'11002'
        cmd=f'/bin/zsh -lc "python3 -B {wrong}/{name} end \'y==1 or y==2 or y==3 or y==4 or y==5\'"'
        out=f"/python/Python: can't open file '{wrong}/{name}': [Errno 2] No such file or directory\n"
        c=dict(command=cmd, output=out, id='cmd', exit=2, lab=True, clipped=False, status='failed')
        retry=dict(command=cmd.replace(wrong,base),exit=0,status='completed')
        rec=dict(id='a',name=name,turns=[dict(id='b',commands=[dict(c,command='[omitted]',output=''),retry])])
        pair=[dict(thread='a',turn='b',call=c)]*2
        self.assertEqual(absent_target(rec,base,pair,'32-R2'),'cmd')
        for key in ['09-S3','other']:
            with self.assertRaises(ValueError):
                absent_target(rec,base,pair,key)
        with self.assertRaises(ValueError):
            absent_target(dict(rec,name='v'+'21000'),base,pair,'32-R2')
        retry['command']=retry['command'].replace('y==5','y==7')
        with self.assertRaises(ValueError):
            absent_target(rec,base,pair,'32-R2')
