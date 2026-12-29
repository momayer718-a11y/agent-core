"""Read-only offline verification of the complete study (standard library only)."""
from hashlib import sha256
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
FILES = {
    'CHECKS.md': 'd3a26996f3cbbb1f12bc3f87f2c30c68ce837a97484731993e14ae517b594534',
    'EXTEND.md': 'a8941d190f7397c365c19cb3392f244f06ffb691c15cc859db088da86c3ae5e4',
    'FAIRNESS.md': '7f77b4366b7f7081f6bbcafac6fb4505a70d5ddf414e7ad7befc224b088ecea7',
    'ODD.md': 'd86d56b0e4ecef09d866ac12ebb645f380882ca2a5f7084670e8d7e668797230',
    'PIVOT.md': '94dfc97f1727c6fda1292245ae41c1669032a8252e383d177e66824dbbadbdcb',
    'PLAN.md': '00cf462422b5678cce7acfe0dea7b0a2b2cc2888c06f2dc3cf64338168e19c17',
    'REPORT.md': '10d5f6b022b08a24660acad994bfef183b8904882cf2a8397ad1d0eb6ca028bb',
    'audit_graph.py': 'd274ffb8e9b03fbed65bfda4f09c206215ec7909bb2e3a8db38085c9b32319bb',
    'audit_local.py': '75941242dbed033dbca5fd0b27ed9799eb78adba6b643230e9d76daa54bfec42',
    'check_witness.py': '16032568e459d2a57645a3227991db6f4c92e22dbab3f53bd705626012aa5015',
    'classes.csv': '0fd6126f3aa3e51dd607fcdd9dedc1dc63c7302b79f3b27ec45591e3ff48e868',
    'examples.csv': 'daf2e7d6fc903a327bfad42674c565a468c0e4c9b42c91985531416117c99178',
    'extension.csv': '3bc67f242e047f2058fe7a3e9f0f4405a0841f431099df46073c0878f414dba4',
    'extension.py': '8de9360235a7328cd8e0289b454c6f7d454b58b7310dd6afab7313af7bfae6ad',
    'fair.csv': '35dbbb14fe0acf98b69bb75a3f0c183fa17a1494aea4c73df429f53af4cb08bc',
    'joint.csv': '63fca8ab070d94d16eeee6a44f61aed8eb7ac818178bbd75c38823a4bba5d4e6',
    'longer.csv': 'a9dfba691fef434deaef9887cea7f62bf422c33ae97b7041579d6aaffc92284d',
    'longer.py': '58efbcdc5d7e1f7d57197f79515ffa8ca4e95892960991617bebc7566b8944c9',
    'passed.csv': '937753d6e8ed000f2f2d7203dd7cc73cc8994cc397c482e6be7f3143d8f137a3',
    'rewrites.json': '0073a1e3c84f4d0642481310f495328c0e3c058aa5c2daef6d60c374172fa6cc',
    'rings.py': '0f138334419ecaf49a419ad04acb10a232458180d52df47838ca64484ece46e5',
    'schedules.py': '8008701d76297e7fbc045d17e553e219340c4730555f7d108f949ba3c3021ce4',
    'seams.csv': '7a09ed738237c4e2b5abebac16ce0f49bcedc00facbba2bb7824a547514ed5dd',
    'seams.py': '93e7fe03d13b571228069409cc2a4a074091b1b24c9a03e9ea91564160243ec3',
    'sizes.csv': '497e44f0e79352dc96d29f362d52dc5de1367038b3454fcdc43e1c7c40db2ce9',
    'witness.py': 'b7bd602b1c5ea24606d50f4c99102bbf250e8be55ff4051bc3d8ccbb11b0ea71',
}


def main():
    data = {}
    for name, digest in FILES.items():
        path = ROOT / name
        if (path.is_symlink() or not path.is_file() or
                sha256(path.read_bytes()).hexdigest() != digest):
            raise SystemExit('Missing or changed file: '+name)
        if path.suffix == '.csv':
            data[path.stem] = path.read_text(encoding='utf-8').splitlines()
        elif path.suffix == '.json':
            data[path.stem] = path.read_text(encoding='utf-8')
    print(len(FILES), 'inputs intact.',flush=True)

    import rings
    import schedules
    import extension
    import seams
    import longer
    import audit_graph
    import audit_local
    import check_witness

    def compare(outputs):
        for key, actual in outputs.items():
            if actual != data[key]:
                raise SystemExit('Reproduction failed: '+key)
            print('Reproduced', key,flush=True)

    compare(rings.experiment())
    compare(schedules.experiment(data['passed'],verbose=True))
    rows, paths = extension.experiment(data['passed'])
    compare({'extension':rows,'rewrites':paths})
    compare({'seams':seams.experiment(data['passed'])})
    compare({'longer':longer.experiment(data['seams'])})

    audit_graph.verify(data)
    audit_local.verify(data)
    check_witness.validate()
    print('OK')


if __name__ == '__main__':
    main()
