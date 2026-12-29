"""Offline, read-only verification. Add --full to regenerate all original searches."""
from hashlib import sha256
from pathlib import Path
import gc
import re
import sys
import time
from xml.etree import ElementTree as ET

sys.dont_write_bytecode = True
BASE = Path(__file__).resolve().parent
EXPECTED = {
    'CHAIN_PLAN.md': '8b2481e366d729340806c0401e15b6360dc2c032481e44adc05cc335c392769d',
    'OPEN.md': 'd370586ab00b2a3da67548483b5d8dd8e69ef544b925bc717f9c0a97833186f7',
    'PIVOT.md': 'bf668eaae6ae9c92c339d96cd541e3990c833bfce7eafdb5ad1cc8d72f80e518',
    'PLAN.md': '5c1f8c44d08ca5013616befd27c197667f3119ba7c1a697eeced23704d34b636',
    'REACH.md': '491d8777e945ab35231525fa51fbdc8d44c4606166dda13803f280d8eda0657b',
    'REPLAY.md': '4fe6ea59ad4e5ea0bc5492e34c42a1d1a481d7dff570964e69d9e82a98f2af6c',
    'REPORT.md': '963b6e4c312dc3f72d0063c95294a6c31ef0cd43383531feeb1b9a670f8f2ca2',
    'SHELTER.md': 'cbcc22179bd031b01e94097d528d303a45c8040b2534f0b8c3c764d83a5bffe6',
    'SHELTER_PLAN.md': '6cba8606585c125f31e42385b27617c7ce3727f76a5cad0b26325faaae9a7015',
    'SPILL.md': 'd190b13ca56440fb5c5f7b197179c05c8686bd7e4cb6184f73893cf6e14c5425',
    'TRACE.md': 'f3244ed739d0325ef0cb56d749919c62a5dc1e7f537775a2c826c94b6f5ee3a5',
    'TRACE_PLAN.md': '09425af360ba6db6a6f9b4affc3ea68fa3d92b31c734eb17edda07e375c27848',
    'after.py': '2bf2f407eec464cf8acdc6af3851f87fdee02af42e3a1e797205e745fe0b63cf',
    'audit.py': '8d773311fed70244877234e4bb9ba0e53439de521a77482c459099419f19becf',
    'break2_0.tsv': 'ebdfd7274ce666f63dc879235a2c305a6180c60f95f3cc2ce1e8c08033e6a51a',
    'break3_0.tsv': '8e8d7f0d3fabd2e3f6dabd079e60e4e6b33607de11a6f71ee3c4c10f30f378c8',
    'break4_0.tsv': '12bb7849b70ed9beb1ddebb89319b67ba128773b63af87e9acec51000876ca5d',
    'break5_0.tsv': '89977b0bd523adf80ae758726d8a5449c1f44d8f6663017dc308174c078c0991',
    'break6_0.tsv': '2ee988b4326ee6ee57571bfff0231fa0cf7fb09b9fab230131bc5f3bb0d61439',
    'break7_0.tsv': 'd0761a25e17ca7b338fe66aea16cfba700b570c44fe4dc8a7453a354d26574a6',
    'break8_0.tsv': 'b32e8988fb52b99e629dab14192db181994034eac15122023a082826149baf43',
    'chain.py': 'ad1a5f225d80865f6abac7ed4e411d416f2ab73daa2400a2433cd766a7f3afee',
    'chain.svg': 'd24419c9fdf21814f6b34355d73befcfa27ab044738a07884319cbedcb1f2ec3',
    'chains.tsv': '210c4f078366afb8041fb73e08d1567a99bf328b46093133dff2a897389c53d7',
    'dose.svg': '961bac61f5e2097c40d93cacb44782e2e970c0d435592759bb58d09a0dfbda22',
    'dose.tsv': 'be6e533a179869c7dfd4319df60b8583f2a23f354a90d430d519058190a2c280',
    'exchange.tsv': '0af4e5e699164a21eab5904ae424bac7ae9e5189f4c03ebbf7617d40f08ab076',
    'exposure.py': '8aac0212b6bc8a50272411f31e2df4773cee5191191903013f1b054305710a76',
    'figures.py': '08d2dca92bf86b9052775b45272ec7a6da212a7ef2aaa1b1d2201fde79101051',
    'geometry.py': '027e85a89dba8b716bad1b7c12914ffced6c2ec63fb1e12c4fa29fb50597b245',
    'line2_0.tsv': '1f1e304688773f4c9e41c3a0a9ae07411ab40f1b189265d6eb9f5701ab702774',
    'line2_1.tsv': '7636303f7654e14b4919d84380a4d1e7cc3a43a3d9a59544303e63300e29a1b6',
    'line3_0.tsv': '78f80fba97b36ff0dc494b2efa45b375432a020b8d176265e4fdba2cfa39a7f8',
    'line3_1.tsv': '5c1a15aa0a4a327bdb024b67ac92dc84c9a22f62663695fa786a47cd7d88fdea',
    'line4_0.tsv': '57bcab878f481acfc2387a2cf205aca90058cf3e03caa90790bb4859817c2e28',
    'line4_1.tsv': '674bd0bccbf6d8c200f31a6310a09bfde4b64b2fe9f6c2309a85bae8f2dab018',
    'line5_0.tsv': '92d0f8858c360531a7bfb953a2b1928104c8820cf2398e49d70061a99e8e4826',
    'line5_1.tsv': '42428171b55b868e5cb8c744c5074039768315269913d3b2cf21563581e79106',
    'line6_0.tsv': 'ee19f07b1c99205cca59ce2cfab912c2c23ddac53b5df9c6feed613c0a4f4d47',
    'line6_1.tsv': '110f4030d97cea4c9f5918d64f4a632437c59180e14991efa050728db80f36eb',
    'line7_0.tsv': '4eedfa33cf742c812ba40be02c7060027499d6d304eebba6ec3840472f5a98be',
    'line7_1.tsv': 'd9588b88cd21ec1255916a9d56ea15c1b34eebc13b4fa4f16a00d5143a684b28',
    'line8_0.tsv': '230930546ed0438ceffb7b48a766be30519443dd4e7d06ae50dec214d94c49ee',
    'line8_1.tsv': 'edfa833ec3664981958f277ce5230aeb34dcc92d8a63eb90267cb8957c388c9f',
    'load.py': 'c24796be09ef8249e313376d1733ef8b00e9ad8847c97d3c429a24fcea5d3a6a',
    'loads.tsv': '37ef6b09c95b297c14dddb4ff5e670334b282531a74bafb52455ba986d820d14',
    'miss.tsv': '0641a957c64fd745974cdf998ce94ab14000f3bf9cd3be3d407d00c461062f50',
    'move_chain0.tsv': '895d04887fdd6efec0cab4f6c908421cd48b3414baca9b448ada3a04262c597a',
    'move_chain1.tsv': '0443fda90f679c7c073ae5735e4b4c3c1fccb1e4963cb208cdc0894c946e3c6c',
    'move_chain2.tsv': '189c081ce1c9114ef596017ff4bccbaa379255fe4aa44f68d43fac54c74db70a',
    'move_chain3.tsv': '67f58160479e22b75492559c36dab520c9e6d482a6c3e191dbcf391e7573c39a',
    'move_ring0.tsv': 'ace48f776f847a1f00aa4032879a15938c218630f5e4d3d48e5e0f236e011d86',
    'position.py': '9eda88c9ebbcdc841d643b53c5d0a4f44fe57a500a55646420ef1b36a7a12f27',
    'price.svg': 'dbb418279024eeec0e2b2a524d267ea01bae97e36e01ce49baffd839c8a6d3a6',
    'residue.py': 'f9f39cf3825210e895411a646a4d999bafc9a0b055e89b0aaf33dd80114b5eb2',
    'returns.tsv': '8f2323ea52a51cd3552e3c5c4c0ac0faff2043be5fc5fd6e38209b28fb142dae',
    'ring.py': 'bca2b92c5ac64060b7a4cdfdba16b34eeb76c98f12abde21a50bb96d88f1fbae',
    'ring.svg': '6176b60eb002c45f1e1e9ace7d87d1950afb742d98a6301246b440b4c658d17e',
    'rings.tsv': '0036cb1155e180db5aa892561cc89527f97179eb3383ce069d9fded7e4e31812',
    'shelter.py': '39322df7815849a1d4341e87161bf14aabb228a7ea2546ca1b57389df0150e03',
    'space_chain0.tsv': 'c597d103a3c203e30e38a19859f7b9b1f3854ec00d389430ed51e4ce1ea7f11b',
    'space_chain1.tsv': '60c24ec5246e051ecc45fc11b6ad5003128faba9223af2b485c54b8e98627500',
    'space_chain2.tsv': '5d5c1c6f6b89e5f29dcdc23991a181b78a255118f59626a0fae704974c1fc2b2',
    'space_chain3.tsv': 'd65cb45544fbe391d0fc9ab2809576e902002245c53ef486593e9c8162fe1fb7',
    'space_chain4.tsv': 'dbe16f51d28b28d641a16120a55adf5fc7de450ab57f1039157b42851513b212',
    'space_chain5.tsv': '95cb97124db4c666dd6ad90383c3b98c1d43d1a3b45b7313abf60a2a6c549eb6',
    'space_ring0.tsv': 'f0f59727c703fa1bea8278ad3474b29cd9ec773b5e15917b8dc41cd78437abe4',
    'stocks.tsv': '8fdbd4b6a0a190c2a654645fedef2ad2f9c86f992be58cfab90f8f7f1b570aea',
    'takes.tsv': '245daca6a804f3b966f16eaa85ceb21c49fa5744c02311fd23124a6f565d5083',
    'trace.svg': '5d3e948bda0cacdd9c9081917f016366e8600303607834ef8d25837261cd3662',
    'wind.tsv': '66c0f4f46f69691ecd07821cceceba9e7ecd43d7a72fd13ce7ca0919851fd04d',
    'wind2_0.tsv': '6e2fa0108185ba6c09b83d3f10cf75b2617693d869330891e1952b3626526599',
    'wind2_1.tsv': '2eb23b8486a8006779775682d0b6d2571d3e311ad8fcfabb4961b852b15037c8',
    'wind2_2.tsv': 'cd57d7b8f32113e4af49463f5571da6ec10edfddf2eae13845509a122c6a8f1c',
    'wind2_3.tsv': '564030562882760704db37ad5ebb59a35341993dffb4e0b845247340f243336b',
    'wind3_0.tsv': '92e1f264164d0ad436c4745fdf8d92c2a7d7551fe10a4d9e1bd0e93374a8d054',
    'wind3_1.tsv': 'a77021fdb589e91a8ed7a21448ec0216249c21183fe188630cb20c2f68791169',
    'wind3_2.tsv': '2ef76bd0bbaa58e32a401a4e18498ae9ab8527b81bcd9de5df022ae61247b458',
    'wind3_3.tsv': 'e27312974613db1292a95d0b15623d2e5022c2480b8c28fabc47efcf9eeecc8b',
    'wind3_4.tsv': 'a6f87562101964ee83aba6befca46139e92610dfa74587e619838a0a2df2c392',
    'wind3_5.tsv': '94d16f8f5cce53bded6a91509776ac1cfaea1c350e85be1c130063e8ca56f18f',
    'wind3_6.tsv': '5791c288a2f7158bfb1bfe8616f54477c4a55c49b5a022ae12c452914b62f74c',
    'wind3_7.tsv': 'd43b720e5c6bacff68ce7c99204a11dc42d6a59f4b069bce76dde9eb20807c0e',
    'wind4_0.tsv': '4df0676c7cc4ff148a2c73c4ad401418bb659d57395855104b98be410065e3c8',
    'wind4_1.tsv': '706d563ff54b4dc77bc83ab072cf21bdab909db2d54aa991b73e0ef63cb6d6de',
    'wind4_2.tsv': '961e410090979e940ed120d0b9d36b3d01f51d9e57ff6175c1f162421688b554',
    'wind4_3.tsv': '8052b54370115501b3e73a83b3e020224893efd550bae52045db2d8f4c7e5cc6',
    'wind4_4.tsv': '080f10d3aec9cce0bd9fb6799a213e1c7b344979f2e701fc8fc8043d14159d1f',
    'wind4_5.tsv': '4d73cfc7b6601b41418ce02eef8d02d274a34cc9949636bb0dd0c19c3e3812c3',
    'wind4_6.tsv': 'adcfd279fe02fee73d5f1bd534f85b8444638d628e8d2ca8838d2d3fd71ef812',
    'wind4_7.tsv': '58b03593371e93f57b16a68829943ff59de836c8bcc62d6b11721fc2a9d4181e',
    'wind5_0.tsv': 'd4809762d4c420fd09b2f73ece3753cc0d32d0a0aaedeb6c234fd653d8a9d46e',
    'wind5_1.tsv': '6650ee5be3caba2086522db45d4b8143eec4eb212a931c9d35973ebc0d3a0e80',
    'wind5_2.tsv': 'c9a99bc5fc569fb981c749c69a62fff22029596a2113f7a8b6391eda1bfe64c9',
    'wind5_3.tsv': 'f1b37250ea0c7c2474d97fda8db82c5de04039426875d2898d065bb048e70626',
    'wind5_4.tsv': '9a0e6cffe9e9fa7164c2e423756fcc32fdeedb06521eef3947ae6eb17fa046a8',
    'wind5_5.tsv': '16f37b38eaa9732a5393b4ae6844d76facd7b27b0a1545d26a38fc658590c7a8',
    'wind5_6.tsv': 'df140e08b50a8857809150b947ada5bffc0641b77988c22b7de3b66cd33b3dcc',
    'wind5_7.tsv': '62c3d18a4253183a88ed8ae6269234bd7d64d3996bae51b93f9241dd90e2266d',
}


def gate():
    if not __debug__:
        raise SystemExit('Verification needs assertions. Omit optimization flags.')
    links = 0
    for name, digest in EXPECTED.items():
        path = BASE/name
        assert path.is_file() and not path.is_symlink(), name
        payload = path.read_bytes()
        assert sha256(payload).hexdigest() == digest, name
        if name.endswith('.md'):
            for dst in re.findall(r'\[[^]\n]*\]\(([^)\n]+)\)', payload.decode()):
                doc, sep, anchor = dst.partition('#')
                assert doc in EXPECTED or doc == 'verify.py', (name, doc)
                if sep:
                    assert re.fullmatch('L[0-9]+', anchor)
                    assert 1 <= int(anchor[1:]) <= len((BASE/doc).read_bytes().splitlines())
                links += 1
        if name.endswith('.svg'):
            assert ET.fromstring(payload).tag.endswith('}svg')
    print('Integrity checked:', len(EXPECTED), 'companion files,', links, 'links', flush=True)


def match(files):
    for file, body in files.items():
        assert file in EXPECTED and file not in MADE, file
        assert (BASE/file).read_bytes() == body.encode(), file
        MADE.add(file)
    print('Rebuilt',len(files),'files starting with',next(iter(files)),flush=True)


MADE = set()


def main():
    if sys.argv[1:] not in ([],['--full']):
        raise SystemExit('Usage: python3.14 -B verify.py [--full]')
    full = '--full' in sys.argv
    start = time.process_time()
    gate()
    import after
    import audit
    import chain
    import exposure
    import figures
    import load
    import position
    import residue
    import ring
    import shelter

    def report(*parts):
        print(*parts,'| CPU seconds',round(time.process_time()-start,1),flush=True)

    def release():
        audit.service.cache_clear()
        ring.variable.cache_clear()
        ring.service.cache_clear()
        gc.collect()

    match(load.tables())
    audit.original()
    report('Diamond: 21875 networks, 1744 takeovers, 7808 missed days.')
    for name,known in [('ring',audit.RING),('chain',audit.CHAIN)]:
        links,n = audit.inspect(name,known,full)
        report(name,'all loss counts checked, independently replayed',n)
        if name=='ring':
            assert not full or n==16873
            match(residue.tables())
            audit.stocks(links,full)
            report('Rebuilt 20669 exchanges. Checked the stability reversals independently.')
        else:
            assert not full or n==113910
        limits = audit.choice_check(name,links) if full else audit.bounds(name,links)
        assert dict(limits)==({'R':11653,'pairs':4344} if name=='ring' else
                              {'R':91653,'F':262,'N':21995,'pairs':79047})
        report(name,'full reachability classes for q >= 3 and relocation counts',dict(limits))
        release()
    match(position.tables())
    release()
    total,n = exposure.check_tables(exposure.EXPECTED,full)
    assert total==258943 and n==(total if full else 3288)
    report('Unequal wear: checked all',total,'loss rows, independently replayed',n)
    report('24 strict starting cases, descriptive checks',dict(exposure.check_returns()))
    match({'returns.tsv':after.table(),'dose.tsv':after.dosage()})
    match(figures.figures())
    release()
    if full:
        report('Rebuilding every material, price and contact cell from full stock.')
        match(ring.tables(lambda h,n:report('Ring H',h,'losses',n)))
        release()
        match(chain.tables(lambda h,n:report('Chain H',h,'losses',n)))
        release()
        assert shelter.control(lambda a,b:report('Unchanged controls',a,'losses',b))==27857
        release()
        match(shelter.tables(lambda h,q,n:report('Exposure H',h,'through q',q,'losses',n)))
        assert MADE=={f for f in EXPECTED if f.endswith(('.tsv','.svg'))}
    report('PASS', 'full' if full else 'standard',len(MADE),'files regenerated byte for byte')


if __name__=='__main__':
    main()
