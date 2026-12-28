"""Synthetic strings only. Never invoke the shell."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .reconcile import confirm_redirect


class SpecialCase(unittest.TestCase):
    def test_requires_two_matches_failure_retry_and_empty_artifact(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            src=root/'item.json'
            reviewed=root/'audit'/'redirect-17'
            reviewed.mkdir(parents=True)
            (root/'reread').mkdir()
            (reviewed/'final.json').write_text(json.dumps(dict(exceptions={'17-S':['failure']})))
            (reviewed/'zero').touch()
            st=(reviewed/'zero').stat()
            expr='y>0 and y<3 or x<1 or x==2 or x>6'
            calls=[dict(exit=0,lab=True,clipped=False) for _ in range(5)]
            bad=calls[1]
            bad.update(exit=1,status='failed',id='event',output='zsh:1: no such file or directory: 3',
                       command="/bin/zsh -lc 'python3 -B sample/alice end "+expr+"'")
            d=dict(name='alice',turns=[dict(commands=calls,start=st.st_mtime-1,end=st.st_mtime+1)])
            ops=[([],None,'see'),(['end',expr],None,'reject'),([],None,'reject'),([],None,'take')]
            counts=Counter(errors=1,commands=5,actions=4,matched=4)
            def setup():
                for dest in (src,root/'reread'/src.name):
                    dest.write_text(json.dumps(d))
                v=dict(visit='17-S',command='event',bytes=0,before=st.st_ino,after=st.st_ino,
                       birth=st.st_mtime,modified=st.st_mtime,single_link=True,
                       receipt=sha256(src.read_bytes()).hexdigest())
                (reviewed/'evidence.json').write_text(json.dumps(v))
            def run():
                confirm_redirect(root,src,d,'sample',ops,counts)
            setup()
            run()
            for key,value in [('output','other error'),('command',bad['command'].replace('alice','bob')),
                              ('exit',2),('lab',False),('clipped',True)]:
                old=bad[key]
                bad[key]=value
                setup()
                with self.assertRaises(ValueError):
                    run()
                bad[key]=old
            setup()
            (root/'reread'/src.name).write_text('{}')
            with self.assertRaises(ValueError):
                run()
            setup()
            (reviewed/'zero').write_text('x')
            with self.assertRaises(ValueError):
                run()
