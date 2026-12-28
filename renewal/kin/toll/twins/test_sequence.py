import unittest
from . import sequence as s


class PublicationOrder(unittest.TestCase):
    def test_count_each_work_page_once(self):
        one='A\t'+s.history.PREFIX+'work/16-RB.md'
        two='A\t'+s.history.PREFIX+'next/05-MOV.md'
        note='A\tfieldnotes/281-abc.md'
        idx='M\t'+s.history.PREFIX+'work/README.md'
        rows,total=s.entries({'a':[note],'b':[one,idx],'c':[note.replace('A\t','M\t')]})
        self.assertEqual(total,(1,0))
        self.assertEqual([q['one'] for q in rows],[0,1])
        self.assertEqual([q['op'] for q in rows],['A','M'])
        for bad in ({'a':[one,note]},{'a':[one],'b':[one]},{'a':[one],'b':[two]},
                    {'a':[note],'b':[note]},{'a':[one,one]}):
            with self.assertRaises(ValueError):
                s.entries(bad)

    def test_stop_counting_after_handover_finishes(self):
        seq={}
        for folder,n in [('work',336),('next',252)]:
            for i in range(n):
                lab=chr(65+i//100)
                seq[folder+str(i)]=['A\t'+s.history.PREFIX+f'{folder}/{i%100:02}-{lab}X.md']
        seq['later']=['A\tfieldnotes/400-later.md']
        self.assertEqual(s.entries(seq),([],(336,252)))
