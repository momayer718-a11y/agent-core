"""A deterministic concordance of the legal numeric text visible in the synthetic trials."""
import argparse
from collections import Counter,defaultdict
from importlib import import_module
from pathlib import Path
from loam import report as base_report
from canopy import report as follow_report
from loam.surface import require,dump

DEST=Path(__file__).resolve().parent/'sites'
LABEL={'loam':'五代','canopy':'斜纹干预','silt':'清零接力','residue':'单格移位'}
GROUPS={name+'-'+str(j): (name,reports.PARTS['group-'+str(j)] if name!='loam' else base_report.SEEDS['group-'+str(j)])
        for name,reports,limit in [('loam',None,4),('canopy',follow_report,3),('silt',follow_report,3),('residue',follow_report,3)]
        for j in range(1,limit+1)}


def mask(picks):
    require(all(type(i) is int and 0<=i<100 for i in picks) and len(picks)==len(set(picks)),'invalid map')
    return format(sum(1<<i for i in picks),'025x')


def unpack(bits):
    require(type(bits) is str and len(bits)==25 and all(x in '0123456789abcdef' for x in bits),'wrong mask')
    return [i for i in range(100) if int(bits,16)&(1<<i)]


def page(r):
    k=r['case']
    return f"../../{r['study']}/live/{k[:2]}/{k[3:]}.md"


def records(h,study,seeds):
    source=sorted((r for r in h.values() if r['case']['seed'] in seeds),key=lambda r:r['info']['seq'])
    require(len(source)==(17 if study=='loam' else 2 if study=='residue' else 6)*len(seeds),'finish this group first')
    for r in source:
        info,c=r['info'],r['case']
        for i,t in enumerate(r['tests']+[r['answer']],1):
            trial=i<=len(r['tests'])
            op='try' if trial else ('take' if info['end'] is not None else 'pass')
            bits=mask(t['picks'])
            require(unpack(bits)==t['picks'],'encoding')
            yield dict(study=study,case=c['id'],seq=info['seq'],version=c['model'],cost=c['cost'],
                       action=op,trial=i if trial else None,code=t.get('expr'),shape=bits,
                       area=len(t['picks']),over=len(t['picks'])>50,harvest=t['n'],score=t['score'],
                       fruit=mask(r['view']['fruit']))


def stage(name,rows):
    study,seeds=GROUPS[name]
    number=name.split('-')[1]
    raw=''.join(dump(r)+'\n' for r in rows)
    facts=stats(rows)
    lines=[f"# {LABEL[study]}第 {number} 组 · 开局或天气 {min(seeds)+1:02d} 至 {max(seeds)+1:02d}",'',
           f"[全部图录](README.md) · [逐行数据]({name}.jsonl) · [回到实验](../../{study}/README.md)",'',
           f"{facts['visits']} 次终结，{facts['try']} 次有效试算，其中 {facts['over']} 次超过容量。{facts['pass']} 次直接放弃。按逐字符区分，有 {facts['spellings']} 条不同原式。",'',
           '点开编号可对照该次现场。超量试算不允许作为最终动作。相同的式子重复试算或再提交都各自保留。','',
           '| 序 | 访问 | 动作 | 进入面板的算式 | 格数 | 得果 | 分数 |',
           '|---:|---|---|---|---:|---:|---:|']
    for r in rows:
        label=f"试 {r['trial']}" if r['action']=='try' else '采集' if r['action']=='take' else '放弃'
        term='`'+r['code']+'`' if r['code'] else '—'
        lines.append(f"| {r['seq']} | [{r['case']}]({page(r)}) | {label}{' 超量' if r['over'] else ''} | {term} | {r['area']} | {r['harvest']} | {r['score']} |")
    return raw,'\n'.join(lines)+'\n'


def stats(rows):
    c=Counter(r['action'] for r in rows)
    return dict(visits=c['take']+c['pass'],over=sum(r['over'] for r in rows),
                terms=sum(r['code'] is not None for r in rows),
                spellings=len(set(r['code'] for r in rows if r['code'] is not None)),
                shapes=len(set(r['shape'] for r in rows if r['action']=='take')),
                **{a:c[a] for a in ('take','pass','try')})


def overview(stages):
    allrows=sum(stages.values(),[])
    total=stats(allrows)
    lines=['# 所有采集算式','',
           '[五代逐次记录](../../loam/live/README.md) · [六种干预](../../canopy/live/README.md) · [清零接力](../../silt/live/README.md) · [单格移位](../../residue/live/README.md) · [早期两轮 1,353 条](../README.md)','',
           f"已成组收录 {total['visits']} 次独立访问的 **{total['terms']} 次有效数值程序**。其中 {total['try']} 次试算，{total['take']} 次最终采集。另有 {total['pass']} 次放弃。去重后有 {total['spellings']} 种写法，最终采集形成 {total['shapes']} 种开格图。",'',
           '逐次实验页随每位封存更新，图录按完整组汇入。原式取面板收到的有效表达式，包含重复和超量试算。面板拒绝、终端失败、自由文字和私人入口不收入算式表。','',
           '| 组 | 动作明细 | 访问 | 有效程序 | 其中超量 | 不同原式 | 终局图形种数 | 结构化数据 |',
           '|---|---|---:|---:|---:|---:|---:|---|']
    for key,rows in stages.items():
        z=stats(rows)
        lines.append(f"| {LABEL[GROUPS[key][0]]} | [{key}]({key}.md) | {z['visits']} | {z['terms']} | {z['over']} | {z['spellings']} | {z['shapes']} | [JSONL]({key}.jsonl) |")
    lines+=['','## 终局图相同，程序文字不同','',
           '只列在两个或更多表面写法中出现过的终局选择。所有空格和括号按实际进入面板的文字保留。不同拼法有时只差一个空格。每种写法链接至图录中第一次最终采用该写法的访问。','']
    variants=defaultdict(lambda:defaultdict(list))
    for r in allrows:
        if r['action']=='take':
            variants[r['shape']][r['code']].append(r)
    for shape,forms in sorted(variants.items(),key=lambda x:(-len(x[1]),x[0])):
        if len(forms)<2:
            continue
        lines+=[f'### {len(unpack(shape))} 格 · `{shape}`','']
        for code,uses in forms.items():
            r=uses[0]
            lines.append(f"- `{code}` 在 {len(uses)} 次终局中出现。[{LABEL[r['study']]} {r['case']}]({page(r)})")
        lines+=['']
    lines+=['## 如何查找','',
           'JSONL 每行一次动作。study 和 case 指向访问，seq 是该实验封存次序，trial 是本次有效试算的序号。version 是分配型号。cost 为 1 时每颗得 10 且空采扣 1，等于 0 时每颗得 1。over 表示超量。shape 和 fruit 各用 25 位十六进制数表示 100 个开关，最低位是左上角，编号为 10y+x。这是可逆的地图编码。','',
           '在根目录运行 `python3 -B -m atlas.sites` 可从各组逐次访问页核对全部收录内容。用下列方式可查同一种终局图在何处出现。','',
           '```python','from atlas.sites import load, unpack','rows = load()',
           'want = {r["shape"] for r in rows if r["code"] == "(x+2*y)%5==0"}',
           'for r in rows:', '    if r["action"] == "take" and r["shape"] in want:',
           '        print(r["study"], r["case"], r["code"], unpack(r["shape"]))','```','',
           '逐格相同只在这个 10 × 10 平面成立。它无法证明同一段记忆被转交，换了坐标范围也未必还是相同的函数。','']
    return '\n'.join(lines)


def load(add=(),dest=DEST,strict=True):
    require(set(add)<=GROUPS.keys(),'unknown group')
    histories={}
    stages={}
    for key,(study,seeds) in GROUPS.items():
        md=dest/(key+'.md')
        js=dest/(key+'.jsonl')
        if key not in add and not md.exists() and not js.exists():
            continue
        if study not in histories:
            histories[study]=import_module(study+'.book').replay(strict=strict)
        rows=list(records(histories[study],study,seeds))
        raw,body=stage(key,rows)
        for p,t in ((md,body),(js,raw)):
            if key in add and not p.exists():
                p.write_text(t)
            require(t==p.read_text(),'changed catalogue '+key)
        stages[key]=rows
    index=dest/'README.md'
    summary=overview(stages)
    if add:
        index.write_text(summary)
    require(index.read_text()==summary,'different catalogue index')
    return sum(stages.values(),[])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--add',nargs='+',choices=list(GROUPS))
    args=p.parse_args()
    print(dump(stats(load(args.add or (),strict=not args.add))))
