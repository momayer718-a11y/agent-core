"""Read-only checks for the central experiments. --full adds both complete censuses."""
import hashlib
from pathlib import Path
import sys

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
SEALED={
    'CROSS.md': 'a4cceb0bcd118d5afb07b7449e4bd21bef4d358fdc4c93093b06fad91b77359f',
    'PIVOT.md': '10bec63bc3b154568cac4fc50872cc0b0a0fa6cde24745d66519854b7a34a4f4',
    'PLAN.md': '4896a08bfbb3cd2bcbe3d39995ed5b0244c14ed22cbf4b6a5814e655be3c9afa',
    'RETURN.md': '4fbc1efcdf97971f6c65717141f880243e0ed83ceaec119330b2ec783c70421c',
    'TEST.md': '930b343d9ecd82f37123bf2dc41786b4c9897d9b7d7441ac9594a28c96adf1cf',
    'TRIAL.md': '6f7b58aa542b95f8f6a6e9c3ca12105582df2ee5824812351932bac93b03fb88',
    'balance.csv': 'ac05b57b4c9f6fbaf52a0057fe895feb4230b5f42b5635bddd013bffdcae049c',
    'cases.csv': 'edfc10b7a6bee855bc322c135f97d459d6b364820019331dddb2bcc06fb08f0c',
    'delay.cpp': 'e4bb1c14313644a56ed7cb20f549ccb762191db17fbb8df5de4c7ace8a402a25',
    'delay.csv': '43f015b390124473d00552492e07997fadf3ddeab0eed4ef345c382a34548629',
    'delay.py': '6a4c217bb9559cdd0a9a1fea6c56fc3b9c081d2278ee289346e8d846b520dd16',
    'effect.csv': 'a37da12fc2a8afa6628e8dc276b83c2812949963a19ecdbb0fdcdce756bdbe6a',
    'fate0.csv': '2011402441812d747f958b0b8a1e2701de9cf59b730142fedb9f5ea23b724690',
    'fate1.csv': '32c9a8380c8653c5a833a7bcfcb3c9bde6833445c03eb3054760848b56e4f9bb',
    'fate2.csv': 'e909e884f1e2d41c9b825dc80146500adeab9d70da099dafb550376baf2c7ce8',
    'fate3.csv': '732f3c1deb59650f8330d5a230177de0a8f8cc1ac0fa078d667ae5262dbd08ad',
    'fate4.csv': '8d7d70f4b472728922486a5ac77208e7ac413e8bbc903df6b2c5b6d1934305de',
    'fate5.csv': '4625d64b86663fdaddcab24bf6dd5e2d53ca4261a8bbd6d9acd61cdbdd8ebc48',
    'fate6.csv': '8249d695b1cbe8f9120776fe2f51dd88836886e73a33c02ab2c45a1f7a09c900',
    'fate7.csv': '7a77fe4a66283bf7d224ce681a4c9b185b959d9268839732ad8c23269d843ee8',
    'fresh.py': 'ac2c40ff7d5f8a8a14fd29191f767e922ec887033baac26286eb42737667d7a6',
    'gate.csv': '68a2f6b23fdbc3424c1eee54c40cfca8ed4f0dbacfaba3c2bb484bc7d2f4ea8c',
    'grid.csv': 'db6ef97af10c8b5d3d54bf7bc563153d7d66de81e8dbbf46a1a09b334ab92ec5',
    'independent.cpp': '1a05bfe56cc1e1feecd422e13bc44e709c4e25b2f9bbe7ea6e6d26c009b01628',
    'independent.csv': '512d44aed943c782cc63b30946e340eb451992ea72e4f8a60d6f9de93e605392',
    'independent.py': '2993b05f3c9c5999e928764e01835a152a02d78215accf27dec48e817b22d075',
    'local.csv': 'a01d4e7da40323937149cd3c8e05ea6c16de4a9f95c52e0d2f1c72dc65b0cdda',
    'loop.csv': '97fa560af9bde7395ba95e854f743b85c95fcb5ee42c4b46eb8378e96ef0ca75',
    'loop.py': '1fe0212ef4f8f6b8561df72b83b502a133b419e8bf895b6dcf4ca4f05c058d0b',
    'old.py': '47547e957ada6739a663151e2daed8ec75ad66c8c6dbac901b7b482e7d680a99',
    'pair.csv': '77eaac73bc2c42248429f0577ebd99d2804399f4c04de7c0fc52c1b8d0d12678',
    'part0.csv': '065b2ebd28d5ae08b1d2a6416fc72fcaf6b545e73c17a6d5e842f1e8e4a93e51',
    'part1.csv': '7fe84a8f0f84565173b1ba0c46e29769f0620db0f81b4b9d847c6f5fffcc84e5',
    'part2.csv': 'aa760bd448caf4adf2f26317cd7120aac587e12a9f11f3c01188a74502492d06',
    'part3.csv': 'dd7b68dc588369294f59194b3a45d13179b111f0191568b3dfdf0bcecd65233a',
    'part4.csv': '9476eb242d0541cb729964f2a3ff31919744cd123335fb310c727e88dd552bde',
    'part5.csv': 'a389eab3f6af6d3cef1d4fd3e5efe52bb3949b4cfe43ed980851fb9384acff16',
    'part6.csv': 'dd3623261f32d4946c4f9831926bc00c1272c6ef45e37eadd30c60c68df49a21',
    'part7.csv': 'ba45ca35346265f9b177ca3993a4246d26273aa3e943c2ef6d7781c064c28a8a',
    'pressure.cpp': '7c14b87b250d234beea525c3c445b01294ff8fd9bff5dac127740ddbfd185f43',
    'replay.py': '2215556fd2dc0b789d9ebd62205dea2908725dab0ae43945cfbb56b0f1b7824b',
    'route.csv': 'f12abaa1f5f9cc53afd8478016a17bb1f1b914b6027eb97a1e5a9d676d4a5bc9',
    'scan.py': 'da01b083d0242f0cdbb82940e830e03b13b3ea4d878abdd8fb79d4443a96148f',
    'screen.cpp': 'b74736601393997f7c55e21fb41cf42fa065d26d7e42e8ab33ba29026e175176',
    'start0.csv': 'e96da323f2985c0f62852b7ed9da3b8a19d400bfe1dfe26f4c126e0f8e7c668c',
    'start1.csv': '616a050ea37453a17f90c1d03dafe481d9eb96a2cab6174d76198397fe0b8011',
    'sweep.cpp': '5a1aa305c06242ec708fa4b8b06205ecfa158eaabb6da0e4fce396282b06b278',
    'sweep.py': '8b833091831cf8c958cb3bf4449d1702569152e61250ac75bcea4fcba88f06ef',
    'switch.csv': '5fce661cbef56703b63b277fb98d2ad08c51896df09afaa2bec929529bb05665',
    'tally.csv': 'f1d40c23abb66d7ba8ed33d6cd1a29b0f4debf04f1ac7a01a5785f391c49376d',
    'tiles.cpp': 'd1b47aac5cb3d241f8d16f6edd443dfa988b558593ea0432bbe90e4e5d091889',
    'tiles.py': '046ac06328140bd4806a0853b6c058074b0e08e44b3a2cf280eb65186c116290',
    'trace.csv': '8cbc72f147e341c502bbdf976a3762b8d6d228b173cfed4fac70a8ddc5867ced',
    'trace.py': '3da6a779fd7b3c61ced73acb761c40b9dd206e49cbd357193b42b90e9b43e464',
    'turn.csv': '57997f9f4e8ac684a42ee3e71f5afcad1de0a571450f4d9bb9276b514aae14b2',
    'view.py': 'c5b55005cb23892b543ba80b18d8e2ea5464f88a355574e34439977417ddb2fa',
    'view.svg': 'd4de848439b9f14b8e7a48b7120a775c002235aaad44ab0a8921ace12c5be8f4',
    'wave.csv': 'a8a674a9fa9c98f9429e734bb09be0354da938f5fec6421dfd9297a63ae63ff1',
    'witness.csv': 'd5716b1765f60e92317e0ceea7a8222c4e3f895853d075bfb1561634c7660bec',
    'witness.py': '1d68d9d676988724c8f2b43d15105c7c9b4b954c1f56390922ca91d31dcd354d',
    'world.py': '5df259748fc02d24cad3db90fecbc30df7ff9ef3c0116c79b75b2058a1673301',
}


def snapshot():
    return {f.name:hashlib.sha256(f.read_bytes()).hexdigest()
            for f in HERE.iterdir() if f.is_file()}


def run():
    if not __debug__ or sys.argv[1:] not in ([],['--full']):
        raise SystemExit('Use python3.14 -B verify.py with assertions. Optional --full.')
    full=bool(sys.argv[1:])
    before=snapshot()
    for f,h in SEALED.items():
        if before.get(f)!=h:
            raise ValueError('Missing or changed file: '+f)
    assert {f for f in before if f.endswith(('.py','.svg','.cpp','.csv')) and
            f not in ('verify.py','check.py')} <= set(SEALED)
    print(len(SEALED),'frozen files verified. Full regeneration:',full,flush=True)
    import old,scan,fresh,tiles,loop,sweep,delay,independent,witness,trace,view,replay
    from world import read
    from collections import Counter
    for row in read('delay.csv'):
        assert int(row['cases'])==sum(int(row[k]) for k in
            ('no_contact','pending_before','pending_after','recovered'))
    rows=[tuple(map(int,v.values())) for v in read('balance.csv')]
    a=delay.summarize(rows)
    assert [a[k]['r5'] for k in [2,3,4,8,0]]==[37,28,26,21,112]
    assert delay.summarize(rows,True)[0]['r5']==2
    h=witness.load()
    assert len(h)==6114 and sum(r['level']>=4 for r in h)==3598
    assert Counter((r['a_final'],r['b_final']) for r in h if r['level']==5)[2,0]==32
    if full:
        old.replay()
        scan.run()
        fresh.run()
        tiles.generate()
        sweep.run()
        delay.generate()
        independent.audit()
    loop.run()
    replay.run(full)
    witness.check(full)
    trace.run()
    view.picture()
    assert before==snapshot()
    print('All requested checks passed. Files unchanged.')


if __name__=='__main__':
    run()
