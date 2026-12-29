"""Read-only verification. Run with python3.14 -B verify.py."""
import sys
sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit('Assertions required. Disable optimization.')
from collections import Counter
import csv
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import audit
import circuit
import ports
import trees
import unit
import weighted


HERE = Path(__file__).resolve().parent


def read(name):
    return (HERE/name).read_bytes().decode('utf-8')


def match(name, data):
    assert read(name) == data, name


def manifest():
    names = set()
    for line in read('SHA256.txt').splitlines():
        digest, name = line.split('  ')
        assert name not in names and Path(name).name == name
        assert sha256((HERE/name).read_bytes()).hexdigest() == digest, name
        names.add(name)
    required = set('''PLAN.md PIVOT.md UNIT_PLAN.md UNIT.md WEIGHTED.md REPORT.md
        audit.py circuit.py ports.py trees.py unit.py weighted.py verify.py
        counts.csv currents.csv groups.csv moments.csv pairs.csv ports.csv
        rejected.csv unit.csv weighted.csv device.svg'''.split())
    assert names == required
    for name in names:
        if name.endswith('.md'):
            for link in re.findall(r'\]\(([^)]+)\)', read(name)):
                assert link in names or link == 'SHA256.txt', (name,link)


def first():
    hits, counts, pairs = trees.census()
    assert hits == []
    match('counts.csv', counts)
    match('pairs.csv', pairs)
    def compare(word, value):
        parents = [[]]
        for char in word:
            if char == '(':
                parents.append([])
            else:
                node = tuple(parents.pop())
                parents[-1].append(node)
        assert len(parents) == len(parents[0]) == 1
        assert trees.y(parents[0][0], F(2)) == value
    match('rejected.csv', audit.small(counts, compare))
    data = list(csv.DictReader(counts.splitlines()))
    assert sum(int(r['trees']) for r in data) == 53271
    assert sum(int(r['pairs']) for r in data) == 634894081
    print('1. Two enumerations, 53271 trees, 32 candidates rejected.')


def second():
    data = weighted.table()
    match('weighted.csv', data)
    circuit.check_weighted(data)
    for row in csv.DictReader(data.splitlines()):
        L = int(row['L'])
        q = L*(L+1)
        assert int(row['n']) == 1+L*(q-1)
        for g, tag in ((1,'1'), (L,'L'), (2*L,'2L')):
            a = F((L+1)*g*(g+L*L), (g+1)*(g+q))
            b = F(g*q, g+q)
            assert a*(q-1) == (L*(q-1)-1)*F(g,g+1)+b
            assert a == F(row['A'+tag]) and b == F(row['B'+tag])
            if g == 1:
                assert (a+b)/2 == F(row['threshold'])
    print('2. 63 weighted pairs, 18 full nodal solves.')


def distribution(spec, voltage):
    # Current after each split via one shunt per vertex and equal sibling loads.
    counts = Counter()
    for copies, t in spec:
        current = voltage*audit.folded(t, 1)
        potential = voltage
        counts[current] += copies
        for degree in t:
            potential -= current
            current = (current-potential)/degree
            copies *= degree
            counts[current] += copies
        assert potential-current == current
    return counts


def full_tree(chosen):
    n, _, quad, w, a, b = chosen
    assert n == 1086 and (a,b) == (F(55,62),F(194,217))
    banks = [tuple((abs(c),t) for c,t in zip(w,quad) if c*sign > 0)
             for sign in (1,-1)]
    assert banks == [ports.LEFT, ports.RIGHT] and (a+b)/2 == ports.LIMIT
    for spec in banks:
        assert 1+sum(count*audit.folded(t,1) for count,t in spec) == F(2269,434)
    moments, summary, currents = ports.tables()
    for name, data in zip(('moments','ports','currents'), (moments,summary,currents)):
        match(name+'.csv', data)
    history = list(csv.DictReader(moments.splitlines()))
    assert [(r['sign'],r['power']) for r in history if r['independent']=='0'] == [('1','6'),('-1','5')]
    h = F(2269,434)
    far = 1/(3*h+2)
    bridge = (2*h+1)*far
    listed = list(csv.DictReader(summary.splitlines()))
    assert len(listed) == 2
    for i, row in enumerate(listed):
        assert row['port'] == 'AB'[i] and row['steps']=='11'
        assert F(row['input']) == h+bridge == F(19572423,3330950)
        assert F(row['far_voltage']) == far == F(434,7675)
        assert F(row['bridge_max']) == bridge == F(4972,7675)
        assert F(row['peak']) == (a,b)[i] and int(row['above_limit']) == (0,2)[i]
        calc = distribution(banks[i],F(1))+distribution(banks[1-i],far)
        calc.update([bridge, h*far])
        found = Counter()
        for r in csv.DictReader(currents.splitlines()):
            if r['port'] == row['port']:
                found[F(r['current'])] += int(r['count'])
        assert found == calc and calc.total() == 2172
    labels = ' '.join(ET.fromstring(read('device.svg')).itertext())
    for item in (a, b, ports.LIMIT):
        assert f'{int(item*868)}/868' in labels
    for bank in banks:
        for mult, t in bank:
            assert f'{mult} 条 × {t}' in labels


def third():
    records, histogram, rows = unit.census()
    match('groups.csv', histogram)
    match('unit.csv', rows)
    chosen = audit.unit_banks(histogram, rows)
    assert len(records) == 57 and records[0][2:] == chosen[2:]
    # Reproduce the initial rank mistake without using it for selection.
    q = ((2,7,6),(3,4,8),(6,7,2),(8,4,3))
    ps = [unit.branch(t)[0] for t in q]
    old = [(p[4],p[3],p[2]) for p in ps]
    assert all(unit.delete_minor(old,i)==0 for i in range(4))
    assert unit.relation(q) == (5,-8,5,-2)
    full_tree(chosen)
    print('3. 32768 branches, 57 identities, full two-port response, 2172 edges per drive.')


if __name__ == '__main__':
    manifest()
    first()
    second()
    third()
    print('PASS')
