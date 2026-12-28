"""Offline verification of the third round. No changes to input files."""
import json
from audit import audit_space, audit_visits, audit_replays
from device import ARMS, RIGS, calibration, csv_text, require, verify
from replay import inputs, rebuild, rejection_tests
from results import arm_summary, comparisons, decisions, replays, rules
from sensitivity import sensitivity


def fixed_stats(rows):
    out = {}
    for mode in (*ARMS, 'reference', 'empty'):
        group = [r for r in rows if r['mode']==mode]
        out[mode] = dict(n=len(group), fees_changed=sum(r['delta']!=0 for r in group),
                         hits=sum(r['cost']==1 for r in group), reachable=sum(r['min_cost']==1 for r in group),
                         total_cost=sum(r['cost'] for r in group), regret=sum(r['regret'] for r in group),
                         hits_by_arm={a:sum(r['cost']==1 for r in group if r['original']==a) for a in ARMS})
    return out


def compare_stats(rows):
    out = {}
    for a,b in [('early','late'),('early','swap'),('late','swap')]:
        group = [r for r in rows if (r['a'],r['b'])==(a,b)]
        savings = [sum(r['saving'] for r in group if r['seed']==rig.seed) for rig in RIGS]
        out[a+'_vs_'+b] = dict(wins=sum(r['win']==1 for r in group), ties=sum(r['win']==0 for r in group),
                               losses=sum(r['win']==-1 for r in group), saving=sum(savings),
                               saving_by_seed=savings, opposite=sum(r['choice_a']!=r['choice_b'] for r in group))
    return out


def policy_stats(rows):
    out = {}
    for policy in ('trend','first','J','gauge'):
        out[policy] = {}
        for arm in ARMS:
            group = [r for r in rows if r['policy']==policy and r['arm']==arm]
            out[policy][arm] = {k:sum(r[k] for r in group) for k in ('correct','matches','regret')}
    return out


def build():
    source_space, successor_space = calibration()
    visits, sources, pairs = rebuild(inputs())
    rows = decisions(visits, pairs)
    matched = comparisons(rows)
    tapes = replays(rows, pairs)
    policies = rules(rows)
    for name, table in [('first',source_space), ('possible',successor_space), ('visits',visits),
                        ('pairs',pairs), ('decisions',rows), ('paired',matched),
                        ('replays',tapes), ('rules',policies)]:
        verify(name+'.csv',csv_text(table))
    totals = arm_summary(rows)
    counts = audit_visits()
    for arm in ARMS:
        for k, v in counts[arm].items():
            require(totals[arm][k]==v, 'independent count '+arm+' '+k)
    require(audit_space()==(len(source_space),len(successor_space)), 'calibration lengths')
    require(audit_replays()==len(tapes), 'replay count')
    opportunity_rows = [r for r in rows if r['opportunity']]
    opportunities = len({r['seed'] for r in opportunity_rows})
    outcomes = {}
    ceiling = 0
    for rig in RIGS:
        group = [r for r in rows if r['seed']==rig.seed]
        both = [r for r in pairs if r['seed']==rig.seed]
        ceiling += max(sum(pair['best']==k for pair in both) for k in rig.menu)
        outcomes[str(rig.seed)] = {arm:dict(choices=''.join(r['choice'] for r in group if r['arm']==arm),
                                            correct=sum(r['correct'] for r in group if r['arm']==arm),
                                            regret=sum(r['regret'] for r in group if r['arm']==arm))
                                   for arm in ARMS}
    def better(a,b,minimum):
        return (totals[a]['correct']-totals[b]['correct']>=minimum and
                totals[a]['regret']<totals[b]['regret'])
    predictions = dict(enough_groups=opportunities>=3, timely_beats_late=better('early','late',2),
                       timely_beats_swap=better('early','swap',4), swap_hurts_vs_late=better('late','swap',1))
    initial = dict(n=len(sources), first_optimal=sum(s['first_regret']==0 for s in sources),
                   second_optimal_given_first=sum(s['second_regret']==0 for s in sources),
                   hits=sum(s['cost']==2 for s in sources), cost=sum(s['cost'] for s in sources),
                   regret=sum(s['cost']-2 for s in sources),
                   avoided=sum(max(c['cost'] for c in source_space if c['source']==s['source'])-s['cost']
                               for s in sources))
    finding = ('同一份余液分别交给三位继任者，及时准确、迟到、换接三种读出的正确数依次为 '
               + '、'.join(f"{totals[a]['correct']}/{totals[a]['n']}" for a in ARMS) + '。')
    return dict(status='complete', planned=32, returned=sum(r['returned'] for r in visits),
                sealed=sum(r['sealed'] for r in visits),
                scope='四组固定材料，8 位初代各留一份余液，每份分给三位新访客，共 24 位继任者。'
                      '程序校准 32 和 192 条路径，另算 96 次规则选择及 120 次固定动作重放。',
                finding=finding, question='同一液位在不同目标下需要相反档位时，继任者能否摆脱高低阈值并按目标调整？',
                replay='python3.14 -B wake/lab10/third/check.py',
                preregistration='558f3ef22e022fbb642f42521c1ab88b44dae96d',
                last_batch='194540580b2a61b9e4bf2ad385f3cc5782c35062',
                actions=sum(r['actions'] for r in visits), calls=sum(r['calls'] for r in visits),
                queries=sum(r['read_at'] is not None for r in visits), errors=sum(r['errors'] for r in visits),
                sources=initial, opportunity_groups=opportunities, all=totals,
                opportunity_only=arm_summary(opportunity_rows), by_seed=outcomes,
                predictions=predictions, contrasts=compare_stats(matched),
                same_choice_ceiling=ceiling, policies=policy_stats(policies), fixed=fixed_stats(tapes),
                post_hoc=sensitivity(rows), rejected=rejection_tests())


def render(data):
    return json.dumps(data,ensure_ascii=False,indent=2)+'\n'


if __name__=='__main__':
    report = build()
    verify('summary.json',render(report))
    print(report['finding'])
    print('OK', report['status'], report['returned'], 'returned,',report['sealed'],'sealed,',
          report['calls'],'calls,',report['actions'],'actions,',len(report['rejected']),'mutations rejected')
