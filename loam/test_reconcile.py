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
