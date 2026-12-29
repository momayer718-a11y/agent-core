"""Offline, read-only verification. Add --full to regenerate all original searches."""
from hashlib import sha256
from pathlib import Path
import re
import sys
import time
from xml.etree import ElementTree as ET

BASE = Path(__file__).resolve().parent
EXPECTED = {
    'COHORT.md': '875246700e89605f0ac098b1c908cc5d0ea4eae033952d3f98e4466de111167f',
    'COHORT_PLAN.md': '55752b8edfb39c2612a127520a9888e92629cbfc80f2b5870e3ac0f588a11685',
    'GAP_PROOF.md': '6a0a95a7b4dbfde64374e1a9bb102829c8a706a7863790ea38bb45ca3cb87bb7',
    'MATERIAL.md': '7e68993938b80ca99159d5165619a966f4871c7ad47b362d3e035f5a42065f6e',
    'ONCE.md': '64e08720706d7d526bc1e244be12054cbd6cb7afa95397e0a8da4b9e1d74c56d',
    'ONCE_PLAN.md': 'ae12b2c7b8fe3c8a60885d30dd7cab7ce62d9ca8a1dba0f9d480bedbf3393ade',
    'PIVOT.md': 'dee4a9ce632622f657ae1ccc673afcfe987050a392f614ce7cf97ad121319489',
    'PLAN.md': '91af63130df74f29d0237f9d4400117fbada24aa47f4aae3689e52a9a14b70e3',
    'REPLAY.md': '6ccba2357028caa92af11f958206b3076b206d10aebf8992cc5b65ce96681110',
    'REPORT.md': '951a5551ba8088b6a2a983952f816af6c2c569e6b3688b4d09d8cf0ef59dd237',
    'WORDS.md': '679482327c912b9e083fec5a84883fbbce0ee1e9aaa0d8e9fd1549736910d4ec',
    'WORDS_PLAN.md': '7e7bf0fc6e8771bfc2e0007d6a1cbe7061d9601c41ce66ccf0ae24316f32d56a',
    'amount.tsv': '0dd175ed6070d6a7b25fdd9d68039d95c7892f4a1c643e23617612352354c140',
    'audit.py': '6655d29e4ccef99ad07cb0b531f432d24f590afd9b0c33a8a906c67e4aacbbab',
    'audit_grid.py': '26ec65cd714fb77fa8244195b6314da9d43caaee1d0d4e226e1476218277f375',
    'audit_once.py': '738f0b8b6e5c078c074ab21d44aaadabc7a5adc637b02a07fdc34d32dc899d09',
    'bed.py': '2bc88b24c584fa3b623dfa51963b829859028d3b05d91b8d81194f080658845b',
    'blocks.py': 'dd93c85a78cab2b2bec2024a3f6662fdec724c26c0163e92c62d363f7a9bd253',
    'blocks.tsv': 'd158e7e6756460605fb269112b8233b5d5881bfc4e4c0e5e2b9ce392a245eea0',
    'bounds.tsv': 'e8da783126e8a5b8506cf2d8d3d05c7f23396526511a2b751252b2347b02cb00',
    'calendar.tsv': '3f8c4c3a01a779c362d316fb7c7fc812053a2be31b1848e3225276e9585903fc',
    'census.py': 'bbc9a97799bb17eb388788f081ddf4f8a7f254f16eed97f0ec829a243ecadfa8',
    'circuits.tsv': '70119e17cbef588ba759704455893176b8e633b5ef544a50e7425f5219bb89af',
    'clones.tsv': 'e6fb2b9bcc740c0b94bb644b6cea76a9cb5ec92c4d196c31fdc6d01767d35b0c',
    'closed.tsv': '2b787aa555e7f8501102ac2ec99667d4f37a5fe7dcdbc35391702248b5a5b42f',
    'closing.tsv': 'c814cb2eb5e7a463303a69e24123c3504137741632a48ccfd494977e30b94227',
    'cohort.py': 'ccd8f0e443945061c8eb8310b7f894058eb46c501402a2ac773cc430ba5a57cf',
    'controls.py': '27e30aa0d4b925a442c2ecdb61094a1cc440843bc738c45a4123e15f75e84c00',
    'cross.tsv': '8671448e956cb74f8b54791cd8e78bdb730a0b4080ad27a448dafca46fc989ab',
    'daily.svg': '1646f367b714c0adef0dae9db0963483cc1d173f5af4282ae47220fd82eef8cc',
    'days.tsv': '8612fc06ff19623f453359a0096ba9cc3c4b90dbc1a0d2014fc53da83642582b',
    'denied.tsv': '4a9d6a8fe1cb98eb8c186952b2fd88291908b1185da760ad42491b5a3683d424',
    'eligible.tsv': '3a13bb69e0d648719730c3bfc93f08854ae491bf878fb5f9707eb0b8bcb2a648',
    'ensembles.tsv': '4e0a17ea7c5c2a4fd6c4d2f8f923631e0e1f022c299e5db82535eb5135efa951',
    'examples.tsv': 'c6aa2f34fe51cb27dd243a96c09edb743c333d7354d0231db0e561fb034237fe',
    'exhibits.tsv': '023fe326dde5dea33abf61b9dfda5724cb5cc91eb895739fe1671b68eda4dbc5',
    'figures.py': '3133385068d9427ff1845486c07cc722239272cb96d57bcef972a8b35b2db1f6',
    'filters.tsv': '469bfae4fd8fe1df6023981875bc092e1ae42f52079d6d8fb128e2cbaebb17d7',
    'focus.py': 'e20ae8511571dfcda19559428d8cccc978349ecc61c663f9b3a9f9c3d7837d05',
    'gaps.tsv': 'f243d8611d0ddee4a90c98b7c8b607de21e640b55c43138e6a113cc241746673',
    'grid.tsv': '9bc6a90d266df9a9ae7546aed0c4fcbc32dbb6143bb0eb35098d82fedc1a33a7',
    'landings.tsv': '4565d2c77694eff39a2bca7b58a79f24ba658bfe78eec18cfe18c1fb64452b99',
    'languages.tsv': 'c94a6c72362b2eb39b580bda94bcd0e640767bbdd1944e957ccb95f77434e41d',
    'lineage.tsv': '12373b0cf6aca9f8e43e021caaddfa4084df4b094dff9458810bf503751ae257',
    'matches.tsv': 'f73f703a90062c6c6d0051cb89df668dd49c3ab2ce8e162449b7381aea13ee5b',
    'once.py': '2a55a23ec49243a4513733de4d54a028a48d4d23547fa88c73267f9a7639c195',
    'once.svg': '5c8230ba0068acbf8fc20d0cbee3d4d9a9f9b24d5b1e7f75a79d6baf81cea47d',
    'opening.tsv': 'f8a4b81ff63a49d67bb8dbe0a6700bb9ca7db55f4ca0f96e6791ba333a81f7ec',
    'patterns.tsv': '1fcc44fb0ba4e3d1026c3a6ba5a4a0ccca9e94acf3745d54dd58007bb4566627',
    'placed.tsv': '77651bf7e55fb46ba38ece5dec941f73d8e725ff8616f6f748200089ea587a51',
    'prefix.tsv': 'f98f2642421d7cfca544ee060f9a1f8034032d8ff4c41ad1998a964db65dcee5',
    'profiles.tsv': '07db0fc371aa13b0d2fcb52149d2b9065c137023aad40f4166ea74eeb0c26cfc',
    'recover.py': '25371c68d312abe3813d25d2d4ad9e37cd9785d61d5ccbee09cad2767d599250',
    'repeat.tsv': 'a00d828fa9d25566957a9a57dd34b6f8f3964a867f64c935046f1a482a3f9db6',
    'rescue.tsv': '58f133897fe9f90383f0bf9c242225de9c96e4373e2e1afa501935dcbf969386',
    'retired.tsv': 'b230c14f0bc652c098a495cfa8d8b972f255ddf949e2eb9254f07ff9b9db5786',
    'scope.svg': 'bde6527dd4d3a8e808efbf88fc1870af4d4afec619f332d7b00fff61a7b4a456',
    'seed.tsv': '882d4d86b0ab08dfe8095d3dbb6c800b5b568ded4d0927b2933afec91e24257d',
    'single.py': '5c383e091824588a300766efaaf2d38876187055277aca0478760655b07cb45f',
    'special.tsv': '9416a78e1c90969ae375b7a16290106fba3b49800101fb5ecb9c5dedb76c2a41',
    'states.tsv': '6791cfaf7dfbf367dfe179bdc5a9ed5addcab207188c30b9ebf1ae1dcad847fb',
    'strata.tsv': '9b1aff2ece33199a3918d7eec0ab65c2120389b67e4824b8a1f5398b51e1e7cd',
    'summaries.py': '09cf7786510853ad20a6b4d6343d200b4c5c4acde3f8486688539ceab9e604e6',
    'swaps.tsv': '007deb9418f81a4146c92fa24d5b3113cd9b4d9c7d088251b24e037a57cb1b0c',
    'switch.tsv': 'ce05741928212cca473d32a8e70befa56d01052fa8b058113316c77b51259721',
    'witness.py': '322eeb0b41c0241c057df8876d150e63cee6190829f87c5dc2af36d623e0bc09',
    'words.py': '2473505eb075c8079cd47fdee48a0c356f2a81f5d470b1969b3b7652cae4dec2',
    'words.svg': '021d04eecb91f503c01ddb1442426d7967434bb057eab81cb2171ad054388b7b',
}


def gate():
    if not __debug__:
        raise SystemExit('Verification needs assertions. Omit optimization flags.')
    allowed = set(EXPECTED)|{'verify.py'}
    assert not (BASE/'verify.py').is_symlink()
    assert all(f.name in allowed or f.name.startswith('.') or f.name=='__pycache__'
               for f in BASE.iterdir()), 'Use an isolated copy of this directory.'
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
sys.dont_write_bytecode = True


def claims():
    from collections import Counter
    from audit import parse,dec,fmt
    from audit_grid import World
    # Core numerical statements are explicit checks, beyond the archived file digests.
    for v in 'ABCDE':
        days = [e for e in parse('days.tsv') if e['trial']==v]
        assert len(days)==45 and days[0]['day']=='3' and days[0]['W']=='N'
        assert Counter(e['diff'] for e in days[1:])=={'+':11,'=':31,'-':2}
        assert [int(e['day']) for e in days[1:] if e['diff']=='-']==[17,39]
    assert sum(e['status']=='limit' for e in parse('ensembles.tsv'))==27
    for e in parse('seed.tsv'):
        a = World(e)
        for r in parse('special.tsv'):
            if r['trial']!=e['trial']:
                continue
            seq,k = a.walk(dec(r['state']))
            assert fmt(min(seq[k:]))==r['orbit'] and r['s']==r['r']=='1'
            for name in 'sr':
                a.certify(seq[k:],r[name],name.upper(),r['block_'+name])
    raw = list(parse('matches.tsv'))
    assert all(e['w_move']==e['u_move'] and e['delta']!='000000' for e in raw)
    assert {r['u_kind'] for r in raw if r['reason']=='hold'}=={'D'}
    assert Counter(r['reason'] for r in raw)=={'speed':55,'hold':22}
    assert Counter((int(r['w_stable'])>int(r['u_stable']))-(int(r['w_stable'])<int(r['u_stable']))
                   for r in raw if r['reason']=='speed')=={-1:10,0:18,1:27}
    seen = Counter()
    for row in parse('calendar.tsv'):
        seen.update({k:int(v) for k,v in row.items() if k!='id'})
    assert tuple(seen[x] for x in 'days win tie lose mixed'.split())==(684283,97808,417750,165484,3241)
    assert tuple(seen[x] for x in 'both_broke both_stable faster same slower'.split())==(41479,39346,2497,32248,4601)
    assert sum(r['retired']=='1' for r in parse('opening.tsv'))==8
    assert Counter(e['change'] for e in parse('placed.tsv'))=={
        'losses':46,'gains':15,'tied_good':417,'tied_bad':3554}
    groups = Counter((r['natural'],r['locked']) for r in parse('closing.tsv'))
    assert groups=={('0','0'):678,('0','1'):1,('1','1'):10,('1','0'):29}


def main():
    if sys.argv[1:] not in ([],['--full']):
        raise SystemExit('Usage: python3.14 -B verify.py [--full]')
    t = time.monotonic()
    gate()
    full = '--full' in sys.argv
    import recover,single,controls,words,witness,cohort,focus,summaries,once,blocks,figures
    import audit,audit_grid,audit_once
    match(recover.seeds())
    for module in [single,controls,words,witness]:
        match(module.tables())
    a,h,profiles = audit.base()
    audit.controlled(a,h,profiles)
    audit.check_sequences(a,h)
    print('Independent audit passed for original histories, controls and schedule witnesses.',flush=True)
    match(cohort.tables())
    for module in [summaries,focus,once,blocks,figures]:
        match(module.tables())
    audited = audit_grid.check_bulk(full)
    print('Independent checks of calendar pairs and interval certificates:',audited,flush=True)
    print('Audit of interventions, placements and block rows:',audit_once.compare_once(),flush=True)
    claims()
    if full:
        def report(h,q,count):
            print('Grid H',h,'q',q,'cumulative recoveries',count,flush=True)
        match(recover.full(report))
    expected = {f for f in EXPECTED if f.endswith(('.tsv','.svg'))}
    assert expected-MADE==(set() if full else {'grid.tsv','lineage.tsv'})
    assert not MADE-expected
    print('PASS',sum(n.endswith('.tsv') for n in MADE),'tables and',
          sum(n.endswith('.svg') for n in MADE),'figures reproduced,',
          'full grid' if full else 'stored frame, use --full for new enumeration',
          'in',round(time.monotonic()-t,2),'seconds',flush=True)


if __name__=='__main__':
    main()
