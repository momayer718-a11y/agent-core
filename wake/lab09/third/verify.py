"""Public entry point. Reconstruct from commands and experimental parameters before reading the summary."""
from boards import require
from check import verify, read, same


def summarize(visits, scores, hidden, tests):
    v = visits['totals']
    ever = scores['ever']
    now = scores['now']
    first = scores['first']['all']
    require(visits['seats']==20 and visits['commands']==40 and visits['errors']==0, 'attendance record')
    require(ever['all']['n']==now['all']['n']==4608 and first['n']==768, 'denominators')

    def errors(row):
        return {m:row[m]['errors'] for m in scores['method_order']}

    return dict(
        status='complete', planned=20, returned=20, sealed=visits['seats'],
        scope='4 组分别由 1 位首访、2 位中间访客和 2 位末访接续，8 条分支共享 4 次首访。另有程序训练 96 场，留出 768 场，每项 4608 个重复前缀判断。',
        finding=(f"4 组实访中 {v['read_diff']} 组回程通断使末位读数不同，固定动作撤去首访送出差异后仅 "
                 f"{v['source_diff']} 组可追溯到首访，程序留出中区间法和逐拍模拟的首次返回预测均错 "
                 f"{first['errors']['interval']}/{first['n']} 场。"),
        question='若中间人能根据读数决定是否同值重写，怎样分开材料直接传递和经选择重新产生的影响？',
        replay='python3.14 -B wake/lab09/third/verify.py', report='REPORT.md',
        visits=dict(commands=visits['commands'], decisions=visits['decisions'], errors=visits['errors'],
                    missing=0, replacements=0, optimal=visits['optimal'], totals=v,
                    fixed_counts=visits['fixed_counts'],
                    first_origin={s:r['fixed']['open']['first_origin'] for s,r in visits['sites'].items()},
                    evidence='实际派出和返回由本机日志核对，公开部分只复原动作和后果。'),
        program=dict(training=96, held_out=first['n'], prefixes=ever['all']['n'],
                     first=first, ever_errors=errors(ever['all']), now_errors=errors(now['all']),
                     opportunities=ever['opportunity']['n'], eligible_errors=errors(ever['opportunity']),
                     arrived=ever['h6']['positives'], remaining=now['h6']['positives'],
                     same_all_ever=ever['all']['same_all'], same_all_now=now['all']['same_all'],
                     visible_without_origin=now['all']['edge_only']),
        posthoc={k:hidden[k] for k in ('groups','first','ever','now','edge_only_now')},
        rejection_tests=tests)


if __name__ == '__main__':
    rebuilt = summarize(*verify())
    same(rebuilt,read('summary.json'),'summary')
    print('PASS', rebuilt['finding'])
