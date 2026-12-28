"""Deterministic, read-only check of the public projections and reference calculations."""
import hashlib
import json
from copy import deepcopy
from boards import HERE, require
from calibrate import calibration
from participants import parse, replay
from predict import freeze
from scoring import evaluate
from indistinguishable import audit
from independent import audit_program, audit_visits


def unique(pairs):
    obj = dict(pairs)
    require(len(obj)==len(pairs), 'duplicate json key')
    return obj


def read(name):
    return json.loads((HERE/name).read_text(), object_pairs_hook=unique)


def index(lines):
    out = {}
    for line in lines:
        row = json.loads(line, object_pairs_hook=unique)
        key = row.pop('key')
        require(key not in out, 'duplicate case')
        out[key] = row
    require(len(out)==768, 'incomplete cases')
    return out


def same(a, b, label):
    require(json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True), label)


def reject(fn, expected):
    try:
        fn()
    except ValueError as e:
        require(str(e)==expected, 'unexpected error '+str(e))
        return expected
    raise ValueError('accepted damage '+expected)


def verify():
    same(calibration(), read('calibration.json'), 'calibration')
    text = (HERE/'visits.csv').read_text()
    visits = replay(text)
    same(visits, read('replay.json'), 'public replay')
    audit_visits(parse(text), visits)
    lock = read('lock.json')
    same(freeze(), lock, 'forecast lock')
    for name, sha in [('lock.json','ad208e64e9080d747d15e37598850d2485dc0e92a5a723d2c5f4c3df1da50a60'),
                      ('visits.csv','b20fd5b97007de44a63b6cd72ecc7e9dc1ef17b76502ec1815a7473a29b484ca')]:
        require(hashlib.sha256((HERE/name).read_text().encode()).hexdigest()==sha, 'digest '+name)
    lines = (HERE/'traces.jsonl').read_text().splitlines()
    traces = index(lines)
    runs, scores = evaluate(lock)
    same(traces,runs,'trace data')
    same(read('scores.json'),scores,'scores')
    audit_program(traces,lock,scores)
    hidden = audit(traces)
    same(read('hidden.json'),hidden,'hidden timing')
    rows = text.splitlines()
    bad = deepcopy(lock)
    key = '0/1/1/H/2/111111'
    bad['forecasts'][key]['state']['ever'] = '111111'
    broken = deepcopy(traces)
    broken[key]['actual']['C'] = '000000'
    tests = [
        reject(lambda: replay('\n'.join(rows[:-1])), 'missing or extra slot'),
        reject(lambda: replay('\n'.join(rows[:-1]+[rows[1]])), 'duplicate slot'),
        reject(lambda: replay(text.replace('14,68,Z,1,1111,40','14,68,Z,1,1110,40')), 'impossible read'),
        reject(lambda: replay(text.replace('1100,31,1110','1100,31,0000')), 'seal mismatch'),
        reject(lambda: replay(text.replace('2,31,B,1,','2,31,B,0,')), 'branch mapping'),
        reject(lambda: index(lines[:-1]), 'incomplete cases'),
        reject(lambda: index(lines[:-1]+[lines[0]]), 'duplicate case'),
        reject(lambda: audit_program(broken,lock,scores), 'independent trace'),
        reject(lambda: same(bad,lock,'forecast lock'), 'forecast lock')]
    print('VISITS',visits['seats'],visits['commands'],visits['totals'])
    print('PROGRAM',scores['first']['all'])
    for metric in ('ever','now'):
        print(metric,scores[metric]['all']['n'],
              {m:scores[metric]['all'][m]['errors'] for m in scores['method_order']})
    print('HIDDEN',hidden['groups'],hidden['first'])
    print('REJECTED',len(tests),tests)
    return visits,scores,hidden,tests


if __name__ == '__main__':
    verify()
    print('PASS')
