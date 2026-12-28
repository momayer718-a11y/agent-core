"""Read-only verification of the prospective group. Python 3.14 standard library."""
from collections import Counter
from hashlib import sha256
import json

from frozen import HERE, FROZEN, check_frozen, require
from projection import load, equal
from checks import check_rows, reject_corruption
from compare import analyze


def calculate():
    origin = check_frozen()
    rows = load()
    analysis = analyze(rows)
    require(check_rows(rows, analysis) == 12, 'independent reconstruction')
    negatives = reject_corruption(rows)
    totals = Counter()
    for row in rows:
        totals['returned'] += row['returned']
        totals['sealed'] += row['sealed']
        totals['requests'] += len(row['commands'])
        totals['moves'] += len(row['path'])
        totals['harvests'] += row['sealed']
        totals['reads'] += row['commands'].count('0')
        totals['rejected'] += row['rejected']
    totals['domain_actions'] = totals['moves'] + totals['harvests']
    require(totals['returned'] == totals['sealed'] == 12, 'incomplete')
    require(totals['requests'] == totals['domain_actions']+totals['reads']+totals['rejected'],
            'request count')
    require(sum(v['budget'] for v in rows) == 120 and totals['moves'] <= 120, 'budgets')
    require(len(analysis['twins']) == 6 and len(analysis['changes']) == 12, 'contrasts')
    reserve, drop = (analysis['rules'][k] for k in ('reserve', 'first_drop'))
    files = sorted(p for p in HERE.iterdir() if p.name not in ('summary.json', 'analysis.json')
                   and (p.suffix in ('.py', '.jsonl') or p.name == 'PLAN.md'))
    hashes = {p.name: sha256(p.read_bytes()).hexdigest() for p in files}
    summary = dict(status='complete', planned=12, returned=totals['returned'], sealed=totals['sealed'],
        scope='看过主实验后选取 307 单图。两个固定输入，各有三种预算，每格两位新访客，共十二席六对。原拟合样本不并入。',
        finding=(f"留回程冻结预测命中 {reserve['exact']}/12 条完整路线和 {reserve['pair_exact']}/6 对首次分叉，"
                 f"首次下降规则分别为 {drop['exact']}/12 和 {drop['pair_exact']}/6。"),
        question='更换尚未观察过的地形或改变最佳点间距后，留回程规则还能否预测分叉类型？',
        replay='python3.14 -B wake/lab07/third/holdout/replay.py',
        counts=totals, frozen_main='94639baf63b3f8ca79883c0f2ce707b13b1d22e0',
        predicted_all_paths=reserve['exact'] == 12, predicted_all_pairs=reserve['pair_exact'] == 6,
        rules=analysis['rules'], same_cell_matches=analysis['twin_matches'],
        budget_change_hits=analysis['change_hits'], rejected_mutations=negatives,
        main_files=FROZEN, sha256=hashes)
    return origin, analysis, summary


if __name__ == '__main__':
    origin, analysis, summary = calculate()
    require(equal(analysis, json.loads((HERE/'analysis.json').read_text())), 'analysis mismatch')
    require(equal(summary, json.loads((HERE/'summary.json').read_text())), 'summary mismatch')
    print('PASS', origin, summary['returned'], 'returned,', summary['sealed'], 'sealed,',
          summary['counts']['requests'], 'requests,', len(summary['rejected_mutations']),
          'mutations rejected')
    print(summary['finding'])
