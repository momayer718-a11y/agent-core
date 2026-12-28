"""Offline reconstruction from anonymous commands. Requires the Python standard library."""
import hashlib
import json
from pathlib import Path
from aggregate import aggregate
from fresh import run as fresh_control, verify as check_fresh
from basin import analyze, bare, schedule
from calibration import run as calibrated
from controls import trace_checks
from independent import audit as crosscheck
from findings import derive
from locks import make_locks,note
from logic import triplet
from precheck import verify as price_check
from residual import run_all as rest_checks

BASE=Path(__file__).resolve().parent
EXPECTED=('PLAN.md','moves.jsonl','lock1.json','lock2.json','lock3.json','lock4.json')


def require(condition, what):
    if not condition:raise ValueError(what)


def canonical(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)


def same(left,right,label):
    require(canonical(left)==canonical(right),label)


def strict_dict(pairs):
    d=dict(pairs)
    require(len(d)==len(pairs),'duplicate key')
    return d


def load(s):
    return json.loads(s,object_pairs_hook=strict_dict)


def rows(root,name):
    return [load(line) for line in (root/name).read_text().splitlines()]


def check_row(row,slot):
    require(set(row)=={'slot','calls','errors','returned','sealed'},'projection')
    require(type(row['slot']) is int and row['slot']==slot,'order')
    require(row['returned'] is True and row['sealed'] is True,'missing or unsealed')
    require(type(row['errors']) is int and row['errors']>=0,'invalid refusal count')
    calls=row['calls']
    require(type(calls) is list and calls and calls[0]==['look'] and calls[-1]==['end'],'boundary')
    require(calls.count(['end'])==1,'closed twice')
    for a in calls:
        require(type(a) is list and all(type(x) is str and x.isascii() and x.isalnum() and len(x)<=5 for x in a),'call type')


def rebuild(moves):
    require(len(moves)==39,'seat count')
    rec,locks=[],{}
    for cfg,row in zip(schedule(),moves,strict=True):
        k=cfg['wave']
        check_row(row,cfg['slot'])
        if k:
            if k not in locks:locks[k]=make_locks(rec,k)
            source,=[z for z in locks[k] if z['seed']==cfg['seed']]
            w=source[cfg['arm']]['world']
        else:
            w=bare()
        r=analyze(w,cfg,row['calls'])
        require(row['errors']==r['errors'] and r['sealed'],'unmatched refusal or terminal state')
        rec.append(r)
    return rec,locks


def evaluate(moves):
    rec,locks=rebuild(moves)
    checks=[trace_checks(r,m['calls']) for r,m in zip(rec,moves,strict=True)]
    groups=[triplet(p,rec,moves,checks) for stage in locks.values() for p in stage]
    rest=rest_checks(rec,moves)
    counts=aggregate(rec,moves,checks,groups)
    return rec,locks,checks,groups,rest,counts


def details(root=BASE):
    moves=rows(root,'moves.jsonl')
    rec,locks,checks,groups,rest,counts=evaluate(moves)
    same(rec,rows(root,'records.jsonl'),'records')
    same(checks,rows(root,'checks.jsonl'),'fixed action tests')
    for k,wave in locks.items():
        same(wave,load((root/f'lock{k}.json').read_text()),'intervention')
        require(note(wave)==(root/f'lock{k}.md').read_text(),'lock text')
    same(groups,load((root/'groups.json').read_text()),'group comparisons')
    same(rest,load((root/'rest.json').read_text()),'rest orientation')
    same(counts,load((root/'counts.json').read_text()),'denominators')
    same(derive(rec,moves,checks,groups),load((root/'findings.json').read_text()),'descriptive comparisons')
    return counts


def digest(root=BASE):
    return {name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in EXPECTED}


def make_summary(counts,program):
    g=counts['interventions']
    end=counts['end']
    fixed=counts['chains']
    chains=len(fixed['restored']['123'])
    early=len(fixed['pre']['123'])
    statement=(f"9 次机会中有效打断 {g['valid']} 次，恢复 {g['restored']} 次，反馈前恢复 {g['pre']} 次，"
               f"连续三次恢复的实访世系为 {chains}/3，三次全在反馈前恢复为 {early}/3，"
               f"每代清空历史再取样的程序也能连续恢复 {program['counts']['all_three']}/3，"
               f"末代 {end['opposite_blank']}/3 组出现方向分叉，{3-counts['opportunities']['final_no_count']} 组无法排除工作石数量的解释。")
    return dict(status='complete',planned=39,returned=39,sealed=39,
                scope='3 个新种子各 13 席，初代 3 席，三次打断各 3 组 9 席，末代 3 组 9 席。共 9 次打断机会，连续恢复只按同一条 D 世系计。程序实验不计席。',
                finding=statement,
                question='若两岸工作石数量、即时运输费和配平步数完全相同，只有堆叠顺序能提示富岸，访客还会在取样前定向投入吗？',
                replay='python3.14 -B wake/lab07/fourth/replay.py',
                eligible=counts['opportunities'],interventions=g,chains=fixed,
                offline_control={k:program[k] for k in ('planned','returned','sealed','counts')},
                final=end,totals=counts['totals'])


FROZEN = {
    "PLAN.md": "a0ed6fb70d8e0dd483184a9c5af2ed11d38a3b8fddae2e6026023ebd7d6a8faa",
    "moves.jsonl": "d7e937bc6240a2db35878f875a37a7fee76d3ef24d90f1a9e1a8035b6e74a31a",
    "lock1.json": "2a32665113288e4aa0ccdab84f9d6b7315c9d2d15d57f9d9975ee941380c00cf",
    "lock2.json": "3c404c8442b33020e0cb527d8f7c36c3496d038c1e6b8edf6c6227f28fba5404",
    "lock3.json": "a17eeaa62b516578f7eab86a4e875461628e49c45127a0ab5bd7590493404723",
    "lock4.json": "5de6962641acf0248368db592771851155e02c7bde57e955bbb1947502989609"
}


def validate(root=BASE,deep=True):
    require(__debug__,'run without optimization to retain all checks')
    same(digest(root),FROZEN,'frozen inputs')
    counts=details(root)
    program=load((root/'fresh.json').read_text())
    same(make_summary(counts,program),load((root/'summary.json').read_text()),'summary')
    if deep:
        same(fresh_control(rows(root,'records.jsonl')),program,'no history control')
        require(check_fresh(program)==25,'shadow paths')
        computed=calibrated()
        same(computed,load((root/'calibration.json').read_text()),'calibration')
        require(price_check(computed)==39,'independent allocation')
        alt=crosscheck(root)
        require(len(alt)==39,'independent audit')
        cuts=[r for _,a,_,r in alt if a=='D']
        require(sum(r['fresh'] for r in cuts)==counts['interventions']['restored'],'crosscheck repairs')
        require(sum(r['early'] for r in cuts)==counts['interventions']['pre'],'crosscheck timing')
    return counts


if __name__=='__main__':
    counts=validate()
    from damage_tests import test
    checks=test(BASE,validate)
    print('39 / 39 confirmed. Two implementations. Rejected corrupt copies:',len(checks))
    print(make_summary(counts,load((BASE/'fresh.json').read_text()))['finding'])
