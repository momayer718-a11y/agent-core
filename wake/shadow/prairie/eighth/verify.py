"""Offline, read-only verification. Run with python3.14 -B verify.py."""
from hashlib import sha256
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
DIGESTS = {
    'DRIFT.md': '71e62c4df2b926cb020565d8eb7798e429ef375a6ce082b7a281df012f295924',
    'PIVOT.md': 'fc0c2b36b65dea1031fec785909ad2af778c7c94988467d91ed530292df59230',
    'PLAN.md': 'e421a1de8661bdb7ea52dbdb737709dab8ace3a0d67b05e6d3a86b2fe5c23883',
    'PROOF.md': '3c88386b1215f7a76c3ed09aad43c19a3e736eee3d731474872f9665d8b51cfb',
    'REPORT.md': '671f5db438e004b4b8af48de8c32304f521fdbf8f5a632c7d6320166178906d9',
    'RESULTS.md': '5eef41009fb75d1cd59d932cb9b7a4daa36de8ab80e465f30a1b22cda16b8c44',
    'audit.py': 'fbb6c47f8b6d5520e7ffae8197977ebcc71567641d20cc9dbfdb8333a08fac7e',
    'certificate.py': '78e088656b587c1f1e9b09fee6b43c75fdbc4a40fbdd2c7da2e422c289fc9eac',
    'drift.csv': '799ce2a4618b103ddef539bc78796aa63a1a0dd34b9ad687194b54895643c37c',
    'drift.py': '75c1cf7d11b9f84518feddb3b68889d68660a229be1eab22d7fbfdfbecada224',
    'first.csv': '26c4e81497f4baf9afe7b4b9291cb6e9303b5bad8b0702ec66e12deaa7732bfd',
    'histories.py': '769b4ff94278f4d17e9950f6df8bcf890ca29a4faba99296d63832283d6722a5',
    'paths.csv': '6d22048e117c896495f173db16ee87314a52488aa18c9f50548caffe4c3963ff',
    'policy.py': 'a9152e41487a7a6b7c73cd93e67fa96b17b54d1481c99204f44dfea8da8de3eb',
    'second.csv': '906008ae2c86b07a51783125f46441b8237199e40eef35abac72757a57ef1ab2',
}


def exact(name, lines, saved):
    if list(lines) != saved[name]:
        raise ValueError('row mismatch in ' + name)
    print(name, len(saved[name]) - 1, 'rows reproduced', flush=True)


def main():
    for name, digest in DIGESTS.items():
        path = ROOT / name
        if (path.is_symlink() or not path.is_file() or
                sha256(path.read_bytes()).hexdigest() != digest):
            raise SystemExit('Missing or changed input: ' + name)
    print(len(DIGESTS), 'input files intact', flush=True)
    import policy
    import histories
    import drift
    import audit
    import certificate

    saved = {Path(n).stem: (ROOT / n).read_text(encoding='utf-8').splitlines()
             for n in DIGESTS if n.endswith('.csv')}
    exact('first', policy.grid(), saved)
    exact('second', histories.rows(), saved)
    roots, paths = drift.tables()
    exact('drift', roots, saved)
    exact('paths', paths, saved)
    audit.audit(saved)
    certificate.branch_check()
    certificate.worlds()
    print('OK')


if __name__ == '__main__':
    main()
