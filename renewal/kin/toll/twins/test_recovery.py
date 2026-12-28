"""Artificial host receipts for a clean stop and a continuation. No live data."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import recovery as rc


class Recovery(unittest.TestCase):
    def test_break_requires_matching_marker_instruction_turn_index_and_progress(self):
        plan=dict(gen=1,names=['a','b']+['seat'+str(i) for i in range(334)])
        timeline=[dict(kind='started',name='a'),dict(kind='completed',name='a')]
        t=dict(id='first',status='completed',commands=[])
        u=dict(id='next',status='completed',commands=[dict(output='sealed 1\nb example 0\n')])
        first=dict(id='local',turns=[t],markers=rc.markers(1),activity=timeline,
                   kinds=['functionCallOutput','subAgentActivity','subAgentActivity'],tools=[])
        h=first|dict(turns=[t,u],markers=rc.markers(2),activity=timeline+[dict(kind='list')],
                     kinds=first['kinds']+['functionCallOutput','commandExecution'])
        logged=[dict(source='same',id='first',message='initial',marker='create_thread',
                     lists=0,activities=2,status='completed'),
                dict(source='same',id='next',message=rc.resume(1,336),marker='send_message_to_thread',
                     lists=1,activities=0,status='completed')]
        with TemporaryDirectory() as name:
            root=Path(name)
            folder=root/'audit'
            folder.mkdir()
            rc.base.write(folder/'initial.json',dict(message='initial'))
            rc.base.write(folder/'break1.json',first)
            rc.base.write(folder/'break1note.json',dict(stage=1,completed=1,started=1,returned=1,message=rc.resume(1,336)))
            self.assertEqual(rc.evidence(root,plan,h,logged),[1])
            for delta in [dict(source='different'),dict(marker='create_thread'),dict(id='unrelated'),
                          dict(message=rc.resume(1,336)+' extra')]:
                with self.assertRaises(ValueError):
                    rc.evidence(root,plan,h,[logged[0],logged[1]|delta])
            with self.assertRaises(ValueError):
                rc.evidence(root,plan,h|dict(markers=rc.markers(1)),logged)
            with self.assertRaises(ValueError):
                rc.evidence(root,plan,h|dict(turns=[t,u|dict(commands=[dict(output='sealed 1\na repeat 0\n')])]),logged)
