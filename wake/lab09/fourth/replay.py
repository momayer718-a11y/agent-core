"""Run from a clean archive. Only Python standard library and this directory are used."""
from copy import deepcopy
import hashlib
import json
from calibration import calibrate
from device import ROOT, SEEDS, require
from study import SCHEDULE, simulate, initial, parent, plan
from evidence import analysis, collect
from opportunity import diagnose
from fragments import check_segments
from independent import check

MOVE_DIGEST = '1ce5b225b452c8870bd6df46c01e2794157538e6585ed8812c63ccfb910bdae1'


def unique(pairs):
    data = dict(pairs)
    require(len(data)==len(pairs),'duplicate key')
    return data


def parse(text):
    return json.loads(text,object_pairs_hook=unique)


def read(name):
    return parse((ROOT/name).read_text())


def same(a,b,label):
    require(json.dumps(a,sort_keys=True,allow_nan=False)==json.dumps(b,sort_keys=True,allow_nan=False),label)


def validate(moves):
    require(len(moves)==39,'slot count')
    ids=[m['slot'] for m in moves]
    require(all(type(i) is int for i in ids) and len(set(ids))==39,'duplicate slot')
    require(ids==list(range(1,40)),'slot order')
    for row in moves:
        require(row['returned'] is True and row['sealed'] is True,'receipt')


def rebuild(moves, locks):
    validate(moves)
    seats={}
    for r in moves:
        i=r['slot']
        s,g,a=SCHEDULE[i]
        if g:
            previous=seats[parent(s,g)]
            same(plan(previous),locks[g][str(s)],'target lock')
        seats[i]=simulate(r,initial(i,locks))
    return seats


def refuse(fn, reason):
    try:
        fn()
    except ValueError as exc:
        require(str(exc)==reason,'wrong rejection '+str(exc))
        return reason
    raise ValueError('accepted '+reason)


def negative(moves, locks, seats, raw):
    bad=deepcopy(moves)
    bad[6]['sealed']=False
    altered=deepcopy(moves)
    altered[0]['calls'][1][-1]='Aad'  # Same local answers, different unseen function.
    forged=simulate(altered[0],initial(1,locks))
    require(forged['trials'][0]['levels']==seats[1]['trials'][0]['levels'] and
            forged['trials'][0]['word']!=seats[1]['trials'][0]['word'],'weak control')
    wrong=deepcopy(locks)
    wrong[2]['227']['selected']='E'
    revoked=deepcopy(moves[0])
    revoked['calls'].append(['run','A'])
    overload=deepcopy(moves[0])
    overload['calls'][1]=['run','A','Aaf','Ocd','Xab','Ede','Nfe','Rcd']
    invalid=deepcopy(moves[0])
    invalid['calls'][1]=['run','A','AOf','OAd']
    tamper=deepcopy(seats[1])
    tamper['trials'][0]['levels']='111111'
    return [
        refuse(lambda: validate(moves[:-1]),'slot count'),
        refuse(lambda: validate(moves[:-1]+[moves[0]]),'duplicate slot'),
        refuse(lambda: validate([moves[1],moves[0],*moves[2:]]),'slot order'),
        refuse(lambda: validate(bad),'receipt'),
        refuse(lambda: rebuild(altered,locks),'target lock'),
        refuse(lambda: rebuild(moves,wrong),'target lock'),
        refuse(lambda: simulate(revoked,initial(1,locks)),'rejections'),
        refuse(lambda: simulate(overload,initial(1,locks)),'rejections'),
        refuse(lambda: simulate(invalid,initial(1,locks)),'rejections'),
        refuse(lambda: same(tamper,seats[1],'changed feedback'),'changed feedback'),
        refuse(lambda: digest(raw+' '),'moves digest'),
        refuse(lambda: parse('{"x":1,"x":2}'),'duplicate key')]


def digest(text):
    require(hashlib.sha256(text.encode()).hexdigest()==MOVE_DIGEST,'moves digest')


def verify():
    cal=calibrate()
    same(cal,read('calibration.json'),'calibration')
    raw=(ROOT/'moves.jsonl').read_text()
    moves=[parse(s) for s in raw.splitlines()]
    locks={g:read(f'lock{g}.json') for g in range(1,5)}
    for event in locks.values():
        require(set(event)==set(map(str,SEEDS)),'lock coverage')
    seats=rebuild(moves,locks)
    same(list(seats.values()),[parse(s) for s in (ROOT/'seats.jsonl').read_text().splitlines()],'seats')
    digest(raw)
    evidence=analysis(seats,locks)
    counts=collect(evidence)
    opportunities=diagnose(seats,locks)
    fragments=check_segments(seats)
    for name,obj in [('counterfactual',evidence),('counts',counts),('opportunity',opportunities),
                     ('fragments',fragments)]:
        same(obj,read(name+'.json'),name)
    direct=check(moves,seats,locks,cal,counts)
    tests=negative(moves,locks,seats,raw)
    print('seats',len(seats),'calls',sum(len(r['calls']) for r in moves),'diagnostic',direct)
    print('D lineages',counts['lines'])
    print('rejected',len(tests),tests)
    return moves,counts,evidence,opportunities,fragments,tests



def summarize(moves,counts,evidence,opportunities,fragments,tests):
    arms=counts['arms']
    d=arms['D']
    f=arms['F']
    w=arms['W']
    lines=list(counts['lines'].values())
    steps=[row for site in fragments.values() for row in site['steps']]
    visits=[r for r in evidence.values()]
    opp=list(opportunities.values())
    return dict(
        status='complete', planned=len(SCHEDULE), returned=sum(r['returned'] for r in moves),
        sealed=sum(r['sealed'] for r in moves),
        scope='3 个独立种子各 13 席，含 3 位首访、三轮各 9 位分支访客和末批 9 席。9 次定向机会，6 个同线相邻窗口，3 条同线三轮。每席两次交付，程序枚举及反事实不增加实访分母。',
        finding=(f"定向切断后 {d['last']['perfect']}/9 席完成新订单，{d['last']['active_rebuild']}/9 精确恢复上一代功能，"
                 f"末批保留现场 {f['first']['reuse']}/3 席首次完整复用，暗反接后 {w['last']['active_rebuild']}/3 席反馈后另造等效通路。"),
        question='把旧功能与不同功能的当前收益和最少调整成本配平，再剪掉中间支点，还会连续选回同一处输入依赖吗？',
        replay='python3.14 -B wake/lab09/fourth/replay.py', report='REPORT.md',
        calls=sum(len(r['calls']) for r in moves), errors=sum(r['errors'] for r in moves),
        quits=sum(len(r['trials'])<2 for r in visits),
        deliveries=sum(len(r['trials']) for r in visits),
        adjustments=sum(r['trials'][-1]['spent'] for r in visits),
        initial_qualified=sum(bool(t['previous']) for t in visits if t['arm']=='D' and t['stage']==1),
        D=dict(opportunities=d['n'],targets=d['eligible'],complete_loss=d['eligible']-d['starts_intact'],
               first=d['first'],last=d['last'],feedback_only=sum(not r['trials'][0]['active_rebuild']
                   and r['trials'][1]['active_rebuild'] for r in visits if r['arm']=='D'),
               adjacent_windows=6,adjacent_restored=sum(r['pairs'] for r in lines),
               lineages_with_pair=sum(bool(r['pairs']) for r in lines),
               triple_restored=sum(r['triple'] for r in lines),original_throughout=sum(r['kept_A'] for r in lines),
               traces=counts['lines']),
        controls=dict(I=arms['I'],S=arms['S'],F=f,Z=arms['Z'],W=w),
        posthoc=dict(
            single_edit_tests=sum(o['actual']['legal'] for o in opp),
            same_payoff=sum(o['equally_good'] for o in opp),
            mask_changes_prior=sum(o['mask']['actual']['selected']!=o['mask']['whole']['selected'] for o in opp),
            on_cheapest_frontier=sum(o['cheapest_in_class'] for o in opp),
            same_signed_pairs=sum(len(r['signs']) for r in steps),
            prior_pairs=sum(sum(r['old'].values()) for r in steps),
            weak_local=sum(bool(r['after_three']) for r in steps),
            older_returns=[[int(i),t['kind'],int(k)] for i,r in evidence.items() for t in r['trials']
                           for k in t['older_matches'] if r['prior'][k]!=r['previous']]),
        negative_checks=len(tests),
        limitations='得分动机不平衡，损坏位置可见，三种子不估计总体频率。席 1 反馈末次未见回显，本机记录与回执吻合。')


if __name__=='__main__':
    summary=summarize(*verify())
    same(summary,read('summary.json'),'summary')
    print('PASS',summary['finding'])
