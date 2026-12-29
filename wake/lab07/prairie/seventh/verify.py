"""Run in this directory with python3.14 -B verify.py. Offline and read-only."""
import sys
sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit('Run without optimization so that all checks are active.')

import json
from fractions import Fraction as R
from pathlib import Path
import re
from xml.etree import ElementTree

import audit
import grid
import isolated
import detours
import lifetime
import routes
import figures

HERE = Path(__file__).resolve().parent
PAGES = ['PLAN', 'PIVOT', 'ISOLATED', 'DETOURS', 'CHECK', 'ROUTES', 'REPORT', 'DATA']


def read(name):
    return (HERE/name).read_bytes()


def links():
    count, inline_formula = 0, 0
    for stem in PAGES:
        doc = read(stem+'.md').decode('utf-8')
        for dest in re.findall(r'\]\(([^)]+)\)', doc):
            if (stem, dest) == ('PIVOT', '1−q'):
                # The original inline multiplication reads as a Markdown link.
                assert 'h[k](1−q)^k' in doc
                inline_formula += 1
                continue
            m = re.fullmatch(r'([a-zA-Z0-9_]+\.[a-z0-9]+)(?:#L(\d+))?', dest)
            assert m, dest
            target = read(m[1])
            assert target and (not m[2] or 1 <= int(m[2]) <= len(target.splitlines())), dest
            count += 1
    assert inline_formula == 1
    return count


def rebuild():
    names = set()
    for stage in (grid, isolated, detours, routes, figures):
        built = stage.generate()
        assert not names.intersection(built)
        for filename, text in built.items():
            assert read(filename) == text.encode('utf-8'), filename
            names.add(filename)
            if filename.endswith('.svg'):
                root = ElementTree.fromstring(text)
                safe = {'svg', 'title', 'rect', 'g', 'text', 'polyline', 'circle', 'polygon'}
                assert all(elem.tag.split('}')[-1] in safe for elem in root.iter())
                assert not re.search(r'(?i)href|url\(|\son\w+=|<!', text)
        print(stage.__name__, len(built), 'byte-identical', flush=True)
    assert len(names) == 17
    return names


def checkpoints():
    # Check denominators and all exact signs used in the headline examples.
    stats = json.loads(read('routes.json'))
    assert stats['sanity'] == [60, 63336]
    keys = ['cases', 'edges', 'primary', 'route_up', 'up_but_risk', 'all_primary_down']
    for section, group, expected in [
        ('grid', 'all', [5040, 12672, 2508, 312, 248, 8]),
        ('grid', 'off_multi', [1284, 3336, 16, 0, 0, 0]),
        ('fresh', 'all', [4096, 13778, 984, 51, 49, 0]),
        ('fresh', 'off_multi', [1660, 5665, 66, 2, 2, 0]),
        ('parallel', 'all', [81, 162, 69, 14, 14, 4]),
    ]:
        assert [stats[section][group][k] for k in keys] == expected
    assert sum(z['total'] for z in stats['draws'].values()) == 6513
    winners = []
    for k, m in zip(routes.SEEDS, (452, 397, 393, 418)):
        assert stats[str(k)]['off_multi']['cases'] == m
        for z in audit.table(f'fresh{k}.tsv'):
            if int(z['off']) and int(z['m']) > 1 and z['signL'] == '+':
                assert z['signRisk'] == '+' and z['m'] == '2'
                winners.append(int(z['id']))
    assert winners == [730260, 740288]
    groups = set()
    for z in audit.table('parallel.tsv'):
        a, b = map(int, z['id'].split(','))
        k = 2*a+b
        groups.add(k)
        assert (z['signL'] == '+') == (2 <= k <= 6)
        assert (z['primary'] == '2') == (2 <= k <= 7)
    assert groups == set(range(25))
    assert R(64*15, 3*17*19) < 1
    # In the pictured mesh every source-to-drain streamline has length 7.
    sample = next(z for z in audit.table('fresh740000.tsv') if z['id'] == '740288')
    es = [e for i, e in enumerate(audit.square(4)) if int(sample['mask']) & (1 << i)]
    cable = audit.linkset((8, 9, 13))
    flows = []
    for opened in ((), cable):
        sol = audit.paths(16, es, opened, 4, 7, es)
        assert all(len(h) <= 7 for _, _, h in sol.values())
        for i in range(7):
            assert sum(h[i] for _, _, h in sol.values() if len(h) > i) == 1
        assert sum(p for _, p, _ in sol.values()) == 1-R(2, 3)**7
        flows.append({e: sol[e][1] for e in es})
    delta = {e: flows[1][e]-flows[0][e] for e in es if flows[0][e] != flows[1][e]}
    assert delta == {(8, 9): R(1, 27), (9, 13): R(2, 81),
                     (8, 12): R(-1, 27), (12, 13): R(-2, 81)}
    assert sum(48*delta.get(e, 0)-(e in cable) for e in es) == -2
    # Shared split at 8. Additional particles land on at most one segment.
    two = (R(1, 27), R(2, 81))
    _, _, few = audit.independent_law(two)
    assert 1-few == lifetime.tails(two)[1]
    assert R(1731, 10000) < 1-few < R(17311, 100000)
    none = (1-sum(two))**48
    assert R(4696, 100000) < none < R(4697, 100000)
    assert 16*R(2, 3)**7 < 1 < 16*R(2, 3)**6
    # Verify the exact probability difference polynomial and the ablations.
    probes = json.loads(read('isolated.json'))['grid']
    assert len(probes['orbit']) == 8 and not probes['missing'] and not probes['outside_orbit']
    for line, s, t, e in [((0, 1, 2, 5), 4, 2, (1, 2)), ((1, 2, 5), 0, 8, (1, 2))]:
        seq = audit.linkset(line)
        records = {}
        for switches in ('00', '01', '10', '11'):
            changed = [j for j in seq if switches[int(j != e)] == '1']
            result = audit.paths(9, audit.square(3), changed, s, t, [e])[e]
            key = ''.join(map(str, line))+f' {s}{t} {switches}'
            f, h, p = probes['f_h_p'][key]
            assert result == (R(f), R(p), audit.vector(h))
            records[switches] = result
        if s == 4:
            old, new = records['00'][2], records['11'][2]
            coeff = [1848*(h-(old[i] if i < len(old) else 0)) for i, h in enumerate(new)]
            assert coeff == [0, -25, 0, 29, 0, 12]
        else:
            for k, v in zip(('00', '10', '01', '11'), (-1, R(-67, 123), R(-67, 123), R(5, 51))):
                assert 48*(records[k][1]-records['00'][1])-1 == v
    # Endpoints of the post-hoc limit, checked by conservation and pressure drops.
    for g, f, z in [(1, R(309, 601), R(12, 601)), (2, R(3, 5), R(0))]:
        w, j = (f+z)/3, (2*f-z)/3
        y = w+z
        assert min(w, j, y, 1-y, 1-f) > 0
        assert 10*y+z == 2 and R(7, 4)*(1-f) == j+f/g
        assert 2*w-j == z


def main():
    print('reference targets', links(), flush=True)
    names = rebuild()
    print('independent small graphs', dict(audit.check_classes()), flush=True)
    assert audit.check_detours() == (111, 13)
    print('independent long routes 111 + 13', flush=True)
    for fn, n, wins, off, loss in [
        (audit.check_grid, 5040, 312, 0, 8),
        (audit.check_pairs, 81, 14, 14, 4),
        (audit.check_draws, 4096, 51, 2, 0),
    ]:
        counts = audit.route_audit(fn(), lifetime.life)
        assert counts == dict(cases=n, up=wins, off_multi_up=off, all_gain_but_down=loss)
        print(fn.__name__, counts, flush=True)
    checkpoints()
    print('OK', len(names), 'outputs and all independent checks')


if __name__ == '__main__':
    main()
