"""Read-only third-round replay. Needs only this directory and Python 3.14."""
from collections import Counter
import hashlib
import json

from field import HERE, require, MAPS
from seats import load, same
from calibrate import calibrate
from checks import verify, challenge
from findings import summarize
import independent
import program
import yield_check
import return_rule


def match(name, obj):
    require(same(json.loads((HERE/name).read_text()), obj), name + ' mismatch')


def controls():
    calibration = calibrate()
    match('calibration.json', calibration)
    summary, ledger = program.simulate()
    require((HERE/'program.jsonl').read_text() == ledger, 'program ledger')
    match('program.json', summary)
    checked = independent.programs(ledger)
    explanation = yield_check.explain(ledger)
    match('yield_check.json', explanation)
    totals = {}
    for cell in summary:
        group = f"{cell['rule']}_{cell['initial_budget']}"
        totals.setdefault(group, Counter()).update(cell['totals'])
    return dict(calibration_mirrors=sum(r['mirror_pairs'] for r in calibration),
                cells=len(summary), paired_rows=len(ledger.splitlines()),
                routes_checked=checked, by_rule_and_initial_budget=totals,
                short_matched_seeds=len(explanation['matched_seeds']))


def supplementary(rows):
    result = return_rule.evaluate(rows)
    match('return_rule.json', result)
    parity = []
    for r in result['pairs']:
        if r['seed'] == 307:
            for arm, goal in [('T', 6), ('C', 5)]:
                far = (r['budget']+goal)//2
                require(r[arm]['path'] == [1]*far + [-1]*(far-goal), 'return budget')
            parity.append([r['budget'], r['kind'], r['decision']])
    return dict(pairs=len(result['pairs']), fits=result['counts'], map307=parity)


def calculate():
    rows, comparisons = verify(list(load().values()))
    match('replays.json', comparisons)
    actual = summarize(rows, comparisons)
    c = actual['counts']
    for label in ('KB', 'KM', 'TC'):
        for result in ('stop', 'opposite', 'same'):
            c.setdefault(label+'_'+result, 0)
        require(sum(c[label+'_'+k] for k in ('stop', 'opposite', 'same')) == len(MAPS),
                'denominator')
    returned, sealed = (sum(r[name] for r in rows.values()) for name in ('returned', 'sealed'))
    require(returned == sealed == 24, 'incomplete')
    require(c['commands'] == c['domain_actions'] + c['reads'] + c['rejected'], 'commands')
    require(c['moves'] <= sum(r['budget'] for r in rows.values()) == 212, 'moves')
    negative = challenge(rows)
    progs = controls()
    extra = supplementary(rows)
    inputs = sorted(p for p in HERE.iterdir() if p.name != 'summary.json' and
                    (p.suffix in ('.py', '.json', '.jsonl') or p.name in ('PLAN.md', 'RETURN.md')))
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    return dict(
        status='complete', planned=24, returned=returned, sealed=sealed,
        scope='四张合成底图各六席，主比较四对第三代。另有 4096 行程序配对，复用 256 个种子。事后变更预算 20 对，不增加访客。',
        finding=(f"擦去初代后，{c['TC_available']}/4 对第三代在仍能移动时读到差异，"
                 f"其中 {c['chain']} 对随后反向移动，符合主判据的共 {c['chain']}/4 对。"),
        question='固定两份真实中间脚印并换新访客，预算在 9、10、11 步之间变化时，首次分叉是否从先停变成反向移动再变回先停？',
        replay='python3.14 -B wake/lab07/third/replay.py',
        registered_predictions=dict(at_least_two_exposed=c['TC_available'] >= 2,
                                    at_least_one_chain=c['chain'] >= 1,
                                    short_more_than_long=progs['by_rule_and_initial_budget']['slope_3']['TC_changed'] >
                                    progs['by_rule_and_initial_budget']['slope_10']['TC_changed']),
        actual=actual, programs=progs, post_hoc=extra, rejected_mutations=negative, sha256=hashes)


if __name__ == '__main__':
    result = calculate()
    match('summary.json', result)
    c = result['actual']['counts']
    print('PASS', result['returned'], 'returned,', result['sealed'], 'sealed,',
          c['commands'], 'requests,', c['moves'], 'moves,', c['chain'], 'of 4 chains,',
          result['programs']['paired_rows'], 'paired simulations,',
          result['post_hoc']['pairs'], 'budget pairs,',
          len(result['rejected_mutations']), 'mutations rejected')
