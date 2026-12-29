"""Offline, read-only verification. Add --full to regenerate all original searches."""
from hashlib import sha256
from pathlib import Path
import re
import sys
import time
from xml.etree import ElementTree as ET

BASE = Path(__file__).resolve().parent
EXPECTED = {
    'CELLS.md': 'c9937dcacd92b7ed1a31c1e903887f35fff1f5d43451e0931cee42dd452d378f',
    'CHECK.md': '7f6b77ea21c9e4e1140d7f2bd03e2834e82de8e7e266088c46b963325393eb7e',
    'CLOCK.md': 'f8cb41bf55ff7e927981b4422ba324feeaea73a992f8f2c07daf4017f84a87b7',
    'DELAY.md': 'aea5de76a31be476e6088f3a23b721809fbd2d024c4e0a3f1212a77321c5f187',
    'DELAY_PLAN.md': 'ceb827ecd0622ba6f48586f881a5e88970c13625fc84b276c79cfa0c9d22b950',
    'PIVOT.md': '1a3309d09a17a9c3fda55f13d49265727562d28ab2c2d4be4a6dad3fa2ebffca',
    'PLAN.md': '403b499c81d7f1999d1d81b7339f30cf11d0fca4521309f1759855d516cd14b1',
    'READ.md': 'c6a29290fd5d103a26d5769b4483cbde178c2d1833b3d3423a5eff80d54e652b',
    'REPORT.md': 'a16e704290421a642b82a09d91c560e68c3f4ff74fa683a3c69fcdc9f0ca3ced',
    'RESOLVE.md': '50c0743a6a42a8bd4868899224ab2e771012cf633eca1fbd0387552cf6770ba7',
    'audit.py': '798adc1cd58f2c41793434fc5e1abbb2228a59cdf50c4601823c707bb762d956',
    'bases.tsv': 'c799b72cdb99880835ba10a2688780ee425aed383652af10df6a334632795d03',
    'cells.tsv': '0ed3a91eacb34ae264c2e493d8749da1833b42587eab0392b53afa47d8bd4bac',
    'clocks.svg': '4bf77cc513d56718b7500896b1cdbb4297996c9d694c3beb526667f5f2faf34a',
    'complete.tsv': '48d6c1422a30bc7760306264ce2edc18a029c9b173c2a8bc8bc96cb985d71c87',
    'cuts.tsv': '8d87dced2901cd7ec71ec9fadf164771f1e25b1bd5e95f70ed0d7d182666f95f',
    'delay.py': '105a8a6a2f243d060d07e8a46bf323a95a52afd9f3cce4e464acf8a0683f166a',
    'delay.tsv': 'ff5dfd7c5ce3543a337505fec26c14a7d3ef4f0668527a9f431055abfdf5b207',
    'diamond.py': '0b879bd24623162f83e7c86554c5e3f2612da33ccc803ec62bc09fb1b1017f3f',
    'examples.tsv': 'b34d56189ac4628519efe63f01620e87287f95cf2b484553417be8a5a0af8238',
    'exclusions.tsv': 'afecc1236c6c4e2f3a9005ebc7959a2d11c0c83bb7b62684328ac4943e3fd12a',
    'figures.py': 'a2d340ac2bbeb89a01babf88160f40e9e128883bcedf1ff9e573990fcb5a8cd5',
    'prefixes.tsv': '6d73629ab05512f08e553ee34509b7e46f123f4ed1267669589c9e0155f56f8a',
    'resolve.py': '106f1289ae449b8e8e3123dd03c0888cc1e229eb926debe8b029b873b3ae5444',
    'resolved.tsv': 'f5d899ae04c03d0063e772e3c60e9c6b12019a49fd89464d93446b7a90639f3a',
    'schedules.py': 'a40e09b1e9005757f08b2220ddcd69a7280d52bc7b5c7cfc2751084c654b4ef8',
    'schedules.tsv': 'd715eef60cf2b5115ffbd45b81db7d6617ca344b4949f54ed6b36bc0a42633af',
    'search.tsv': '105fee4323d716eef828d87ebc45c5d64f4813e92b26c7e94177f20065ae53c3',
    'sensors.tsv': '001a8bc166ee1ef1e608e5d69891d223fd472dfc3baaf07d77a9990a28924ce6',
    'slants.py': 'd3d3fb3294aaa0cddb347faed6f6f0c9b944b70d3b0981e0c151e6282ec2fe69',
    'two_days.svg': '9a78a8daf147ae0182770d9e06383a24c142db82fa0960b18fd7e9b7245f82ca',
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
        assert (BASE/file).read_bytes() == body.encode(), file
    print('Regenerated:', ' '.join(sorted(files)), flush=True)


def main():
    start = time.process_time()
    if sys.argv[1:] not in ([], ['--full']):
        raise SystemExit('Usage: python3.14 -B verify.py [--full]')
    gate()
    import audit
    import diamond
    import slants
    import delay
    import schedules
    import resolve
    import figures

    match(diamond.collect())
    audit.grid()
    print('All 21875 graphs, 42120 withdrawals and static substitutes checked.', flush=True)
    assert audit.audit_examples() == 1028
    print('Fractional order classes and 1028 example settings verified.', flush=True)
    match({'delay.tsv': delay.table()})
    audit.delay_check()
    print('Regrouped all 1529077 cells. Rechecked 30226 delayed interventions.', flush=True)
    audit.sensor_check()
    audit.proof4()
    print('Original schedules, sensors and failure horizons replayed.', flush=True)
    match(resolve.tables())
    audit.proof5()
    audit.neighborhood()
    print('Verified all 76 joint and 4328 pair decisions, ranks and matching lower bounds.',
          flush=True)
    match(figures.figures())
    if '--full' in sys.argv:
        print('Full original searches follow.', flush=True)
        match(slants.tables(lambda h: print('All-real sweep through H =', h, flush=True)))
        match(schedules.tables())
    print('PASS. CPU seconds:', round(time.process_time()-start, 2))


if __name__ == '__main__':
    main()
