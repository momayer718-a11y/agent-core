"""Read-only replay and cross-check, using the Python 3.14 standard library."""
import contextlib
import hashlib
import io
from pathlib import Path
import runpy
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
DIGESTS = {
    'CONTACT.md': '77e6b9875b9971edff1b7311ae75cadc05d634c92bc5af883650baa3d59eddf7',
    'CONTROL.md': '120370e90f9490f962f5e2358226629c4fa466d1f8baa5994ee6f8b180bea991',
    'MINIMUM.md': '18a2407624bffd1134e8eb0ead2c6bb329d91d208b68aefa394f61ac93c21d2d',
    'OUTCOME.md': 'a86e1d1fb15e79c4c925e075450eeb93c38461130766c5d3028c11e91920ca83',
    'PIVOT.md': '983da7bd47d84f13fc6397faec80de9f2c5566cbe568cdb703c0cd6c2e04bb1d',
    'PLAN.md': '82786718f8ed44a784e80f9cce9c3ef6b877b431674874464a3298daf35428a3',
    'PROOF.md': 'a542cb3d7df684bf19294e2c6be2e6002526ac5594d649d0ef778e90f183b96e',
    'REPORT.md': '7d2e8ff19ea6d8e2f338ef4433968c9fbbd33f6b3fc5e6e15fca13cfd71556e3',
    'audit.py': 'fad5d344777e5b6c3028b57765bd9693d81da2b5ccc35d45d7ed793a3281fb31',
    'check_contact.py': '99f7c15c12639d514ff45f751ec6a5a054b63abb972953375de10cbb3939c642',
    'check_service.py': '53d061ad298356930077777b57963c501638738d5aefc91f0c3c9344910cea13',
    'compiler.py': 'ef0dea2545e1b3123efcd294c84a30eb37e061f281a88e7563dd882ea031dea2',
    'contact.jsonl': 'c1af68f6562f0af214fb3fa621822e270621c86ab1bb32292075b7a9fe1f8841',
    'contact.py': '07c80749747ced4185c058b53a6b212be1ab709448308a1e48d5a8048b2efeca',
    'contact.svg': '07d9eb83d9efd63389862ff314647c1715c7003bea69259ab3b7e8e41d0597ba',
    'demo.py': 'a7db553f79e121a0c60291be097e31afdd5bf113834adb72c154b55af12d113e',
    'ring.jsonl': '387c97f13ecf75f92fa28ce7045fd170246dc6a8135c9a9c5fb1511eeaf0b01a',
    'ring.py': '59176ef861b92bd52892d293afa41c4879e2e143b200a6f01b9a8bc7107ee61f',
    'service.jsonl': '3faf207ac05295a1af7a80d6008f8546d74ea3991278ffc4a22e460e2b0343ac',
    'service.py': 'f79e12b56a6b11e3589b1d9bc27c7a38b36e14820a014141c9ebe9d3dc3ede54',
    'timing.jsonl': '09f20d7d0483623ce0b6248c5847a7eb69ed6053e70bbf5310f43a91470dd2de',
    'timing.py': '47eab15cba8fe17b6e6c38a388c2aa993f68cb21131083f6af8528e10776a4af',
    'write.jsonl': '9599789881da2f2c2919ec5a7e14f62f9bedb6385feab369d8bc4b3fa09f3cac',
    'write.py': '6e3d16e9029ab3c1fa6e8ca433ca7382d11df23de3614035981abad4f994fead',
}


def identical(actual, expected, name):
    if actual != expected:
        raise ValueError('mismatch in '+name)


def main():
    for name, digest in DIGESTS.items():
        identical(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(), digest, name)
    print('files checked', len(DIGESTS), flush=True)

    for survey in ('ring', 'timing', 'write', 'service', 'contact'):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            runpy.run_path(str(ROOT/(survey+'.py')), run_name='__main__')
        record = survey+'.jsonl'
        identical(out.getvalue().encode(), (ROOT/record).read_bytes(), record)
        print('replay', record, flush=True)

    from audit import check_ring, check_times, check_writing
    from check_service import check_service
    from check_contact import check_contact
    from compiler import compile_ordered
    from demo import diagram
    check_ring()
    check_times()
    check_writing(compile_ordered)
    check_service()
    check_contact()
    identical(diagram().encode(), (ROOT/'contact.svg').read_bytes(), 'diagram')
    print('OK')


if __name__ == '__main__':
    main()
