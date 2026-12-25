"""Curate only numerical programs from two completed studies. No private input in replay()."""
import ast
from collections import Counter
from functools import lru_cache
from itertools import groupby
import json
from pathlib import Path
import re
import sys
from commons import material,observe,panel
from regrowth import environments as e, history, criteria, pairs
from loam.surface import require,dump

ROOT=Path(__file__).resolve().parent
SAVED={'m3','score','score2','ans'}
WHITELIST=(set('xyzabcuvwpqgt') | set('fee good taken tapped'.split()) |
           set(panel.REDUCE) | set(panel.CELLS) | SAVED)
ACTIONS={'calc':'试算','end':'公式交数','put':'保存'}
MODES={'empty':'空手','formula':'交算式','list':'手填'}
COLS='xyzabcuvwpqgt'


def code_ok(code):
    require(re.fullmatch(r'[a-z0-9 .,()<>=!+*/%&|\-]+',code) and not re.search(r'\d{10}',code),
            'invalid formula alphabet')
    tree=panel.parse(code)
    require(all(k.id in WHITELIST for k in ast.walk(tree) if isinstance(k,ast.Name)), 'unexpected reference')
    return tree


def export(old, prior):
    baseline=observe.gather(old/'study')
    visits=[]
    pairs.historical(old)
    for (seed,t,arm),v in sorted(baseline['visits'].items()):
        actions=[]
        end='empty'
        rejected=0
        for a in v['details']:
            op=a['action']
            if op=='reject':
                rejected+=1
            if op=='end':
                end='formula' if a['expr'] else ('list' if v['outcome'] is not None else 'empty')
            if a['expr']:
                label=a['args'][1] if op=='put' else ''
                code=' '.join(a['args'][2:]) if label else a['expr']
                code_ok(code)
                require(not label or label in SAVED,'unexpected handle')
                actions.append([a['ord'],op,code,label])
        visits.append(dict(study='C',desk=seed+1,step=t+1,arm=arm,model=v['model'],kind=v['kind'],
                           task=bool(v['view']['request']),end=end,reject=rejected,actions=actions))
    rows=history.gather(prior,prior/'visits',strict=True,phase=0,legacy=old)
    for v in sorted(rows,key=lambda a:(a['seed'],a['arm'],a['model'])):
        actions=[]
        for j,(args,_,kind) in enumerate(v['ops'],1):
            if kind in ('calc','formula'):
                code=' '.join(args[1:])
                code_ok(code)
                actions.append([j, 'calc' if kind=='calc' else 'end', code, ''])
        visits.append(dict(study='G',desk=v['seed']+1,step=1,arm=v['arm'],model=v['model'],kind='G',
                           task=False,end=v['answer']['mode'],reject=sum(k=='reject' for _,_,k in v['ops']),
                           actions=actions))
    return visits


@lru_cache(maxsize=80)
def panel_g(seed,arm):
    return e.geometry(seed,arm)


def render(records):
    desk=records[0]['desk']
    lines=[f'# 第 {desk} 桌 · 两轮数值算式','',
           '[口径和全表](README.md) · [去记忆后的几何结果](../regrowth/GEOMETRY.md)','',
           '按访问列出有效原式。每行括号里保留操作序号。空手、手填、交算式表示最后动作。拒绝数包括该次访问中所有被面板拒绝的操作。','']
    for study,group in groupby(records,lambda r:r['study']):
        if study=='C':
            lines.extend(['## Commons · 有可继承物件','','G 是轨迹，L 是计分。前四个时刻共用一条线，后续按空请求 Q、工作 W、复原 R 分开。',''])
        else:
            _,key=panel_g(desk-1,'B')
            mapping=' '.join(k+'→'+key['roles'][k] for k in COLS)
            lines.extend(['## Regrowth · 只有当下读数','',f'B、D 从原名到屏幕名的映射为 `{mapping}`。A、B 有含义说明。C、D 只有采样序号说明。以下保留屏幕上的字母。',''])
        for r in group:
            title=(f"时刻 {r['step']} · " if study=='C' else '') + r['arm']+' · '+r['model']
            lines.extend([f"### {title}",'',
                          f"{r['kind']}，{'有请求' if r['task'] else '空请求'}。{MODES[r['end']]}。拒绝 {r['reject']} 次。",''])
            if not r['actions']:
                lines.extend(['无成功算式。',''])
            for j,op,code,label in r['actions']:
                tag=(label+' = ') if label else ''
                lines.append(f'- {ACTIONS[op]}（{j}） `{tag}{code}`')
            if r['actions']:
                lines.append('')
    return '\n'.join(lines)


def validate(records):
    counts=Counter()
    syntaxes={'C':set(),'G':set()}
    hits=Counter()
    frozen={}
    positions=set()
    for r in records:
        d,study,arm,step,model=(r[k] for k in ('desk','study','arm','step','model'))
        require(1<=d<=20 and study in ('G','C') and model in e.MODELS,'unknown row')
        require(r['end'] in MODES and r['kind'] in 'GL' and r['reject']>=0,'unknown outcome')
        slot=study,d,step,arm,model
        require(slot not in positions,'duplicate position')
        positions.add(slot)
        counts[study+'_visits']+=1
        require(r['end']=='formula' if any(t[1]=='end' for t in r['actions']) else r['end']!='formula',
                'inconsistent exit')
        if study=='G':
            v,key=panel_g(d-1,arm)
            require(arm in 'ABCD' and not r['task'] and step==1,'wrong condition')
        else:
            require(arm in 'PQWR' and 1<=step<=13,'wrong former visit')
        hit=False
        last=0
        for j,op,code,name in r['actions']:
            require(j>last and op in ACTIONS,'action order')
            last=j
            if op=='put':
                require(name in SAVED and name not in frozen and not r['task'],'different named object')
                frozen[name]=code
            else:
                require(not name,'unlisted object')
            code_ok(code)
            counts[study+'_'+op]+=1
            syntaxes[study].add(code)
            if study=='G':
                panel.Grid(v,{}).run(code)
                hit|=bool(criteria.test_formula(code,key['roles'])['role'])
            elif not 5<=step<=11:
                # Quiet periods use wholly synthetic, reconstructible inputs.
                if name or ('m3' not in code and 'score' not in code and 'ans' not in code):
                    v=material.panel(r['kind'], material.sample(r['kind'],d-1,step-1),False)
                    panel.Grid(v,{}).run(code)
                    counts['C_quiet_recomputed']+=1
        if hit:
            hits[arm]+=1
    require(frozen.get('m3')==pairs.ORIGINAL and set(frozen)==SAVED,'wrong collection')
    require(hits=={'A':11,'B':7},'changed geometry count')
    return dict(counts=dict(counts),forms={k:len(v) for k,v in syntaxes.items()},found=dict(hits),objects=frozen)


def save(records):
    print(dump(validate(records)))
    (ROOT/'formulas.jsonl').write_text(''.join(dump(r)+'\n' for r in records))
    for desk in range(1,21):
        subset=[r for r in records if r['desk']==desk]
        (ROOT/f'{desk:02d}.md').write_text(render(subset))


def replay():
    data=[json.loads(line) for line in (ROOT/'formulas.jsonl').read_text().splitlines()]
    for d in range(1,21):
        subset=[r for r in data if r['desk']==d]
        require(len(subset)==45 and (ROOT/f'{d:02d}.md').read_text()==render(subset),'book differs')
    return validate(data)


if __name__=='__main__':
    if len(sys.argv)==1:
        print(dump(replay()))
    elif len(sys.argv)==4 and sys.argv[1]=='export':
        save(export(*map(Path,sys.argv[2:])))
    else:
        raise SystemExit('no arguments for public checks')
