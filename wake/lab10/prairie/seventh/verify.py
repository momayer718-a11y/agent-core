"""Offline, read-only reproduction. Run with Python 3.14 and -B."""
import hashlib
import os
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
if not __debug__:
    raise SystemExit('Assertions are required')


def readonly(event, args):
    if event == 'open':
        _, mode, flags = args
        if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            raise PermissionError(event)
    if event.startswith(('socket.', 'subprocess.', 'os.exec', 'os.spawn')) or event in (
            'os.system','os.rename','os.mkdir','os.remove','os.rmdir','os.truncate',
            'os.symlink','os.link','os.chmod','os.utime'):
        raise PermissionError(event)


sys.addaudithook(readonly)

# Integrity of the companion files, separate from the substantive checks.
DIGESTS = {
    'DATA.md': '5dde8676c659a7dfc81ffb0d46f4dd1a8f01144b946cde368398d4d89fb06964',
    'PIN.md': '37aceae42e69ce85e9e6c0a70d352320fa8891ee3c7e71fcbdb6de3c991ecfc7',
    'PIVOT.md': '3af176090c210a9774407be64dfc893b9f8fdf1333b8e525f6ddaed66c3859d9',
    'PLAN.md': '402f150f90edf1a8ab3ac913a71c12e303d79c0ced713939fedbe2cdd5268b6b',
    'PROOF.md': '2ed34eeb8eb3f69e7bc8dd69da20e973d31344cbefbab4a7ccd4ceb8be613628',
    'REPORT.md': 'a5e4b1b77854e112b0b4795ea6daaab18746f377ee7fe775c7e433765fb13185',
    'RETURN.md': '5d2b29e2e0a2835352ed4740227f757ba61414c85760c35f20efffb6d3e44202',
    'SHOES.md': 'fe47cac4c247aed081e61e9cc14f8a7bb57268b640ac1cd536175349b670cd86',
    'admitted.csv': '2ef74126dd84553efa7df30b9950ff55c56576099e31736c826de6de210ec4d0',
    'by_length.csv': 'bc9bbd94b50cf850fdfa9b224ce9c588679d806b1eb13c467bb34fb120c78876',
    'check_first.py': '60c3f72696ade93bd0a38b14f548312edd59fdd1facbda14d252cac35a47a5b9',
    'check_fourth.py': '73d511ad3536982de61a6fbc257643bce0e9a2b804e798e93ade89fc595ebc9a',
    'check_second.py': '985246f474dd8f907afb0bc65829bf76d25a5d56bfe407d9996b6d10b2a1dcf9',
    'check_third.py': '4cafab6ba995c87ca675af55a2f37fa81d6e0ef5d8bd2ed0c4f47d9d27232fd6',
    'cuts.csv': '01ca31dccd4d25be32c9ed383203ecc69f00809f34579fdaf2ff2a09a51252d9',
    'cuts.py': '563900279f04633fc988a7d1d1b878300e9922674325ee252277667eeb5077b7',
    'diagram.py': '801e21971b08fd998d88b2ad7f5e1a63b29ba22eb44ef5d112b653cd819da472',
    'entrances.csv': '93be734f7c4ac9de9d4f5ad22aec3e6816a4b53d85b8639b7b26070cccb2cfe2',
    'family.py': 'cc3da3fb5358ab037b2c3f4ab8458e627f738c5157a3e059b3229c5328f181f2',
    'family_cuts.csv': '450fb19390efe8d7fec2eea84c12663feba303ce7779c80902297a283203bd01',
    'family_trace.csv': '769275414a7d215399ba33e8d848ebfcdaa8d5647609a761a790fcf8c586121d',
    'feet.csv': '88ffe3c61c4b8e369c0e35abc2d0a4ec51f3e01a5e04e406576ff4b7f84e9cbe',
    'first.py': 'bc57985e439aec4da3e4cfb936147fda40a10d9c5996d821ccd81a24d502f43b',
    'first_cost.csv': '922316e5331b7e8f9067e6c8a259c174b8bf95991c3de60968a826c1dbd00ec7',
    'fixed.csv': '0d0ac731052e7d2433e1dc3165d098a31a94042b5a50ad7d98c04a6769e681f2',
    'fixed_cuts.csv': 'c69a74d055ce47b0a7e76eeba756e47f1040e379b79154874be64fdceac83a3b',
    'fixed_entry.csv': 'a2b2aab91d9af4fb0dd8839840ee2270d557adfe8f959ccdabf6fabb3ec8d585',
    'fixed_loss.csv': '4ff0b4e43a3d31c330052ef1a81579ba7a69400cc72c7a4010f3da986fee8123',
    'flows.csv': '8fee145fe7418577622e8595b0c7babab6d63b483d4678dcb4b1e21a46346099',
    'fourth_cost.csv': '99f7c3ff713be1571b552a37425be4627e92d6ee1105f978dea4bc4060378783',
    'history.csv': '79974011fd0b237d150a353c815096f27aead03f0a2a70cbbc2e91193059cf0d',
    'holes.csv': '7f113d604a835bff5a934b09a9dc0892bb677a97d9deab4aad5a8f946b262a7f',
    'junction.py': 'ab0e5c20ffea776260174e20be269cf56d40f4c1f423f0a6b94431e0a8d3e732',
    'layers.csv': '5e8bdfeab0bf11ffe5e284df67dbfb994192b1bd1c4fde798555f4e55c1bfb55',
    'mounts.csv': '22a7efb80e488162ca05bbfdec7a9e67db8284bee26ed0dc2842be09248d2b17',
    'orbits.csv': '9f944d29d574d771735566b8a4c14ccf250edd11ad08311947213311d9daed90',
    'pairs.csv': '92a524aa2fedf35fb73c435ad84edd4bc65517e3843d9deb1f72069a586c5c3e',
    'phase_tests.csv': 'b037a94ecea93f9d0110606c0d09275b1de68a17b6776e4c63b318ec65a3ce5f',
    'replay.csv': '41944e6b4e673343d4c9f17dfb218d3a577b7f34f98837e82ffe40e954411123',
    'return.svg': 'a9c0cabc5d0ea0ded5afcf2ea03870d42cec4ed480e45cf01f1bf12567ecefab',
    'reverse.csv': 'fa650e644e9f0f805c008259e290f6976357d1d018188d6bef1f80334b44ea8f',
    'rings.csv': 'be70a87737af786e16022cf7efbd869ab8a78caac5b686a1dbe5ce6124798ed7',
    'second_cost.csv': 'bfd8607a1cfe6ba54c3b5f5dad109bdaaf15df8c534827acfdd4842fa7edbcb2',
    'shoes.py': '720489a70f0a4b7295f7d69e3c627c4682aa545e2721cffbf678b3f2fbcd5720',
    'third_cost.csv': '331670e56be191d6552616bb285b387dccbbd7e511257e0274b0ce18883bba86',
    'transfers.csv': '3432df44053f6bf36250da4fc46091e10396dba0617dee4c920327bc4167f5d2',
    'wheels.csv': '8a891a22805d0d1c54d710a2a87ce039008023c29198b30facd4aa4b71256cb7',
    'witnesses.csv': '36ce1e65227b641f5fcc3c4c815846561b192c59a2a70419b19fd17537d94357',
}


def check_files():
    for name, expected in DIGESTS.items():
        path = ROOT / name
        assert path.is_file() and not path.is_symlink(), name
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected, name
        if name.endswith('.md'):
            for link in re.findall(r'\]\(([^)]+)\)', path.read_text(encoding='utf-8')):
                assert link in DIGESTS or link == 'verify.py', (name,link)


def check_reports():
    from collections import Counter
    from check_first import records
    # Totals for the tables and the conditions reported in prose.
    layers = list(records('layers.csv'))
    metrics = 'n both U_only S_only neither strict need_after U_live_free_lives'.split()
    for h, expected in (('0',[28621,105,52,53,28411,5,4,137]),
                        ('1',[10938,126,48,3,10761,0,0,128])):
        assert [sum(int(r[f]) for r in layers if r['hit3']==h) for f in metrics] == expected
    originals = {(r['m'],r['mask']):r for r in records('pairs.csv')
                 if r['strict']=='1' or r['need']=='1'}
    replayed = set()
    for r in records('replay.csv'):
        key = r['m'],r['mask']
        donor = dict(U='S',S='U',Uc='Sc',Sc='Uc')[r['body']]
        assert r['support']==donor and r['drop']==originals[key]['d'+donor]
        replayed.add((*key,r['body']))
    assert len(originals)==9 and len(replayed)==36
    assert Counter(int(r['dU'])%13 for r in records('transfers.csv') if r['dU']!='-1') == {5:20100,12:14427}
    assert max(int(r['dU']) for r in records('transfers.csv')) == 207
    assert sum(r['waits']=='0' and r['dU']=='-1' for r in records('transfers.csv')) == 211
    assert sum(r['loop_waits']!='0' and r['dU']=='-1' for r in records('transfers.csv')) == 1348
    cuts = list(records('cuts.csv'))
    assert all(r['cut']=='-1' for r in cuts)
    assert Counter((int(r['skip'])>=0,int(r['ban'])>=0) for r in cuts if r['skip']) == {
        (True,True):264,(True,False):85,(False,True):233,(False,False):119}
    assert sum(int(r['exempt'])>=0 for r in cuts if r['exempt'])==9
    assert sum(bool(r['exempt']) for r in cuts)==92
    feats = list(records('admitted.csv'))
    assert Counter((r['mutual'],r['stalled']) for r in feats)=={
        ('1','1'):44,('0','1'):157,('0','0'):24}
    assert sum(r['dS']=='-1' for r in records('reverse.csv'))==35
    assert sum(r['strong']=='1' for r in feats)==0
    fixed = list(records('fixed_entry.csv'))
    assert [sum(r[k]=='1' for r in fixed) for k in ('mutual','strong')]==[19,16]
    assert sum(r['strong']==r['zero']=='1' for r in fixed)==11
    assert sum(r['m']=='28' and r['strong']=='1' for r in fixed)==7
    old = {(r['m'],r['mask']) for r in feats if int(r['pads'])==2**2+2**8+2**16}
    assert old=={(r['m'],r['mask']) for r in fixed if int(r['m'])<=18}
    assert sum(int(r['n']) for r in records('fixed.csv') if int(r['m'])<=18)==1872
    totals = []
    for stem in ('first','second','third','fourth'):
        rows = [(int(r['ticks']),int(r['count'])) for r in records(stem+'_cost.csv')]
        totals.append((sum(n for t,n in rows),sum(t*n for t,n in rows),max(t for t,n in rows)))
    assert totals == [(197902,17423556,277),(908823,24321978,580),
                      (2568224,780442,238),(757504,7556283,4847)]
    assert sum(n for n,_,_ in totals)==4432453 and sum(t for _,t,_ in totals)==50082259


def main():
    check_files()
    import first, cuts, shoes, family, diagram
    import check_first, check_second, check_third, check_fourth
    from junction import lower
    rebuilt = set()
    stages = [(first, check_first.audit_first), (cuts, check_second.audit_second),
              (shoes, check_third.audit_third), (family, check_fourth.audit_family)]
    for module, audit in stages:
        for name, body in module.make().items():
            assert name not in rebuilt and (ROOT/name).read_bytes()==body.encode('utf-8'), name
            rebuilt.add(name)
        lower.cache_clear()
        audit()
        sys.stdout.flush()
    check_fourth.audit_fixed()
    assert rebuilt=={f for f in DIGESTS if f.endswith('.csv')} and len(rebuilt)==29
    assert (ROOT/'return.svg').read_bytes()==diagram.draw().encode('utf-8')
    check_reports()
    check_files()
    print('VERIFIED | 4 studies | 29 tables and diagram | independent checks passed')


if __name__ == '__main__':
    main()
