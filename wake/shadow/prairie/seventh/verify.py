"""Read-only rebuild from the files next to this script. Python standard library."""
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
BASE = Path(__file__).resolve().parent
PROGRAMS = ('blind', 'noise', 'fault', 'bound')
REQUIRED = ({name+'.py' for name in (*PROGRAMS, 'audit', 'witness', 'verify')} |
            {name+'.json' for name in PROGRAMS} |
            {name+'.md' for name in ('PLAN', 'PIVOT', 'NOISE', 'FAULT', 'ADDRESS', 'REPORT')})


def integrity():
    lines = (BASE/'SHA256.txt').read_text(encoding='utf-8').splitlines()
    listed = set()
    for line in lines:
        digest, name = line.split('  ')
        if name not in REQUIRED or name in listed:
            raise ValueError('unexpected or duplicated name: '+name)
        path = BASE/name
        if path.is_symlink() or not path.is_file():
            raise ValueError('expected a regular file: '+name)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('checksum mismatch: '+name)
        listed.add(name)
    if listed != REQUIRED:
        raise ValueError('incomplete manifest')


def main():
    if not __debug__:
        raise SystemExit('Run without optimizations so that all assertions are checked.')
    integrity()
    import blind
    import noise
    import fault
    import bound
    import audit
    import witness

    results = []
    for name, module in zip(PROGRAMS, (blind, noise, fault, bound), strict=True):
        assert Path(module.__file__).resolve() == BASE/(name+'.py')
        actual = json.dumps(module.run(), sort_keys=True, separators=(',', ':'))+'\n'
        assert actual.encode() == (BASE/(name+'.json')).read_bytes(), name
        results.append(json.loads(actual))
    first, second, third, lemma = results
    assert len(first['worlds']) == 2 and len(first['removals']) == 245
    assert [r['cost'] for r in second['coverage']] == [245, 280, 325, 385, 469]
    assert sum(r['config_count'] for r in second['coverage']) == 75086
    assert sum(r['boundaries'][0]['intersection'] for r in second['fixed']) == 31
    assert {(r['e'], r['s']) for r in second['fixed']} == {
        (e, s) for e in range(3) for s in range(5-2*e)}
    assert {(r['e'], r['s']) for r in second['adaptive']} == {
        (e, s) for e in range(5) for s in range(5-e)}
    assert sum(r[m][w]['states'] for r in second['adaptive']
               for m in ('repeat', 'cap') for w in ('O', 'M')) == 228165
    assert [r['call'] for r in third['controls']] == ['M', 'O', 'O', 'O']
    assert [(r['bases'], r['traces'], r['errors']) for r in third['strategies']] == [
        (185472, 217224, 0), (17153, 33113, 0), (184128, 215712, 0), (18169, 34325, 0)]
    assert sum(r['count'] for r in lemma['main']['profiles']) == 97539
    assert lemma['main']['minimum'] == [280, 287, 295]
    assert lemma['miniature']['valid'] == 121072
    print('Four recomputations match. Replaying direct votes and independent counts.')
    assert len(witness.run()) == 13
    checks = audit.check(*results)
    assert checks == dict(damage_masks=12392, short_automata=60, full_automata=60,
                          slow_examples=17, star_traces=500374, clone_checks=386064)
    print(json.dumps(checks, sort_keys=True))
    print('OK')


if __name__ == '__main__':
    main()
