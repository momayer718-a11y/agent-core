"""Read-only audit. Python 3.14. --full adds all screens, including C++17."""
import hashlib
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
SEALED={
    'audit.py': '441d72fc2922b76f8c3b7096d709957d167d89e3595c08ae76972149e0475326',
    'bench.csv': 'f2a8f200b8e5f012b5ac3187ca2aa1dd72d93c5133ce773c878262619cdd5920',
    'board.csv': 'b3a50a4048263dd191e9b2ff4826f437f5eb82c7836f00addf2c178359c4990a',
    'board.py': '4c7030b705771dedbb5381cc82a69f1570156b065b82ff7dee5512ee2321e3ec',
    'cases.csv': '3bf033a3950f928e847c504ad9f051a49d272a45bedfa172d35d9fddc6b6d721',
    'challenge.csv': 'd99100d5bb6e471c8828a277aebbbf966254546ca025ad312805f1ee0792449f',
    'control.csv': '4cd798595fc1631db1fe6cc90f7ed537c0c7e93387b1034fe0364ab4ae3802a9',
    'counter.csv': 'afcafe132146f868e8d618ea98bd903155fd14c29126f50479e7d4fb69615520',
    'counter.py': '2f57be0225b29b4cc08e7c4b7d4f4c8862e547debd3d0dc5e5b1345e743665d6',
    'cycle.csv': 'd461aef0e6ed63adb3b5f9493c886b307d1eb43ad92402d9a80507a46adb9cbb',
    'episodes.csv': '37e0f0e45d26b67bd7a591b32c2209f6188eaaeb00f7ede33472b1237b2d983e',
    'first.csv': '7bebc51a8f4ce09c07db2e96f4cdcd0cde35c97fea45c8ec6fc90c073cf9eeae',
    'grid.csv': '41ca0cf94469349ff58f7d7b383441ef2d508c452ee568f98492ca9911779138',
    'history.csv': 'e25ae234546877dd0afdf202a8e0c87f173b5e676e79a45bf4ea718eb30858a9',
    'history.py': 'a0ba014cf7c65cd6903f3f66c299197995eb9ca317da8ec1895633a368a67f8c',
    'holder.csv': 'ff5a12c17bac768f84a9385c88b8f91513f78c5bc9cedbdcd437f6a31ae792eb',
    'holder.py': 'd36d22c15821b3c937ae806298706d4f932184bd146c0481c7317995b8cbbab4',
    'marks.csv': '82439d8bcc03d85d5d642d885391a429656a1277e3a0304c00963daf8e05c400',
    'mirror.py': 'c3f5fa0a9232735498c115b04338f8151a644361fd6520c1ccf8ca81f6670fc4',
    'panel.csv': '94d1b244f42840f68d47a5a58a795be93a84b677ba846720781a5993bcb2af7b',
    'panel.py': '4c01f41284003250ea8774a28b7a4ec80ab296afe8db1092b699352f704d8bc6',
    'part0.csv': '942dcf7b1936194f02cca47ee91914b2d3b144f0740b3faa744e0d6f13fdf01b',
    'part1.csv': '0e7a44bb4ec17664cacb048fbe4882929c3e82f567a1bef712983497bfb197b4',
    'part2.csv': 'fca1a824ab762a1828d0dab71741635f2b63c60a29f898158220ba81ac3e9528',
    'part3.csv': '412b1a814d7c241874d6ebb479253cd501879871d5270734a15aceca18c94470',
    'part4.csv': '27d866fa36457f0cdebc38c1ffc852a95960ab7d501b6ed317931ae7ae60ecbe',
    'part5.csv': 'f5749d7b1d0564834203196620899c3bfd0ff970191160d98f35e96530fa3289',
    'part6.csv': '94f25e6815dbace629e1637e1c56b55dad3670f14ad5a97a419052a46b4374dc',
    'part7.csv': '592077aed929e76640ffd72adc5e097b013e12ab45038f2287dae61049ff7c41',
    'repeat.csv': '71ec0ccf34316eb29d13299144c3f16481bf44657b98cd7978763241c269a757',
    'repeat.py': 'eb89d37dd85ab9a6da62c1d44997071915286eab4cc5553854050bb454beb22b',
    'replay.py': '1f1c54b6480c8fc877f116a578875c8c6d529855b322f98a5181d6436bd51d71',
    'risk.csv': '03a347773444421c6fbf3561c8d3aabeba3b1581c1d1ac45e4e12f5de85f1828',
    'route.csv': 'f12abaa1f5f9cc53afd8478016a17bb1f1b914b6027eb97a1e5a9d676d4a5bc9',
    'scan.py': '33c7f193c170322e43177b2747ef0e914fdc92a5a119e569c1d029f344f7f917',
    'screen.cpp': '0bc9c3fce0a920a3ea7bdda9022bdfce24c3e8d41ca86921a19feccdf3d438e6',
    'second.csv': 'ca3cce88845136c0be8eada9765b55b8d185f16735a93d0ed0958392a5538219',
    'seed.cpp': 'c359070b56f24d88061007aa7f8874f7dcac88fe2fb0a571506a39bca58087ac',
    'seed.csv': '409406998cfd695a545c2ea968ac155faf14e3c75f1fa310243ec7a85b2c6a89',
    'seed.py': '4d3d0e9060cff9ea6b381ae27858028224677afa905212c4205b8cc2c0547945',
    'source.cpp': '02bebe49135f63f350e50a35e14283b719a3d2537ba869c5fadea11ff698d7f9',
    'source.csv': 'f9b104bd1fe947c021679b9cccbeb84e7b6942475ba9863cb36f951fa1679327',
    'source.py': 'ef124e2700d47ae8eb1daf018220a039f7f0ffed18a0ced6303e9b0fd43e8b35',
    'start0.csv': '6eeaa19c48c69694684f2882b64247b79c4f4d5490cae2fdbe2413a8353b90f3',
    'start1.csv': '049d116142c8107fd5153bac4c53e9b19972f65af3c216a157d6d72f1236520b',
    'test.csv': '6f9053debe10e0589b8f7319800916196491fe5438e72f82e3fa146bac48fe81',
    'test.py': '1c95d349451d184c38a3a2e6eec97fc6bca0a43fae8932e7117b768886a46ff5',
    'trace.csv': '75d832fd2b67765856eec7b011450ee2552f4e85a9c30115a221217ed01e6f0d',
    'trace.py': '3de97a9f1b46017752411f3638619b6ad4bb0e2db0ad92e47cfbd06393ce5668',
    'trials.csv': '3de0f222f30b7d32d0a3465dd868f4630d59146bed8257c37a9672b7093cfdb0',
    'view.py': 'da3c2a0591cac532f50fe6cd9a6bd094072124ec3f74713bac9dc2f3c9548e5a',
    'view.svg': 'e6b53beb289d159d90997f4120fdd6b39d742a11e01090cf79a14d2135ce0177',
    'world.py': '07d7eb255d459ad56bfa38af758c404ead3e2ed7d23fc8339716bf8ef22c8109',
}


def snapshot():
    return {str(p.relative_to(HERE)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in HERE.rglob('*') if p.is_file()}


def single(full):
    import board,counter,history,mirror,panel,repeat,replay,source
    from world import emit,read
    previous=HERE.parent/'ninth'
    if previous.exists():
        emit('source.csv',source.HEADER,source.records())
        emit('panel.csv',panel.PANEL,panel.extract())
    else:
        print('Isolated copy. Using frozen source and panel, without re-extraction from stage nine.')
    first,second=replay.run()
    emit('first.csv',replay.SUMMARY,first)
    emit('second.csv',replay.RETRY,second)
    if full:
        sites,details=mirror.run()
        emit('cases.csv',mirror.SITES,sites)
        emit('control.csv',mirror.EVENT,details)
    emit('counter.csv',counter.FIELDS,counter.run())
    train,transfer=repeat.run()
    emit('repeat.csv',repeat.ALL,train)
    emit('challenge.csv',repeat.EACH,transfer)
    if full:
        board.material(False)
        board.compute(False)
    # Every retained two-encounter row, including time shifts and losses.
    history.audit()
    assert sum(len(v['codes']) for v in read('cases.csv'))==269784
    assert sum(len(v['codes']) for v in read('bench.csv'))==266112


def pair(full):
    import audit,holder,scan,seed,test,trace,view
    from world import emit,read
    if full:
        with TemporaryDirectory() as tmp:
            summaries,routes=scan.run(scan.compile_for(tmp),scan.POPULATION)
            emit('grid.csv',scan.CELLS,summaries)
            emit('route.csv',scan.DETAIL,routes)
    data=list(read('route.csv'))
    audit.check(data,full)
    for name,header,rows in zip(['history.csv','cycle.csv','trials.csv'],
                                [audit.ARM,audit.TIMES,audit.COST],audit.lead(data),strict=True):
        emit(name,header,rows)
    arms,singles=holder.run()
    emit('holder.csv',holder.CROSS,arms)
    emit('marks.csv',holder.SINGLE,singles)
    test.main(build=full,write=False,full=full)
    emit('seed.csv',seed.HEADER,seed.collect(full))
    emit('trace.csv',trace.DETAIL,trace.data())
    view.verify()


def run():
    if not __debug__ or sys.argv[1:] not in ([],['--full']):
        raise SystemExit('Use python3.14 -B verify.py with assertions. Optional --full.')
    full=bool(sys.argv[1:])
    before=snapshot()
    for name,h in SEALED.items():
        if before.get(name)!=h:
            raise ValueError('Missing or changed file: '+name)
    assert set(SEALED)=={k for k in before if k.endswith(('.csv','.cpp','.svg','.py'))
                         and k not in ('check.py','verify.py')}
    print(len(SEALED),'source and data files verified. Full reconstruction:',full,flush=True)
    single(full)
    pair(full)
    assert before==snapshot()
    print('All requested checks passed. Files unchanged.')


if __name__=='__main__':
    run()
