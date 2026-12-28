"""Publish only typed counts and pre-existing public keys from a local receipt audit."""
import argparse
from collections import Counter
from importlib import import_module
import json
from pathlib import Path
from loam import world
from loam.surface import require

N={'loam':544,'canopy':144,'silt':144,'residue':48}
NAMES={'loam':'五代主世界','canopy':'一次采集的六种后果','silt':'清零一次再恢复','residue':'只挪一颗'}
TECH=('errors','failed_input_redirect','failed_quote','failed_expansion','failed_target','script_rejected','closed','past_limit')
TOTALS=set(TECH)|{'commands','actions','matched','reordered'}
HOST={'assigned','returned','peak','dispatch_order_mismatches','resumes','roster_reads'}


def nums(v,legal):
    require(type(v) is dict and set(v)<=set(legal),'unreviewed audit field')
    require(all(type(n) is int and 0<=n<=100000 for n in v.values()),'unreviewed number')
    return dict(sorted(v.items()))


def select(name,raw):
    n=N[name]
    keys=import_module(name+'.book').CASES
    require(len(keys)==n and raw['public']==raw['checked']==raw['second']==n,'incomplete audit')
    require(not raw['exceptions'],'open exceptions need separate review')
    host=nums(raw['host'],HOST)
    require(host['assigned']==host['returned']==n and 0<host['peak']<=3,'allocation')
    totals=nums(raw['totals'],TOTALS)
    require(totals['matched']==totals['actions'] and totals['actions']>=2*n,'unmatched action')
    models=nums(raw['models'],world.MODELS)
    expected=Counter(c['model'] for c in keys.values())
    require(models==expected,'allocation balance')
    incidents={}
    for k,v in sorted(raw['technical'].items()):
        require(k in keys,'unreviewed identifier')
        r=nums(v,TOTALS|{'turns'})
        incidents[k]={j:r[j] for j in TECH+('turns',) if r.get(j)}
    for j in TECH:
        require(sum(v.get(j,0) for v in incidents.values())==totals.get(j,0),'technical counts')
    require(sum(v['turns']-1 for v in incidents.values())==host['resumes'],'different retry count')
    overlap=sorted(raw.get('turn_overlap',[]))
    require(set(overlap)<=keys.keys(),'unknown cohort')
    return dict(study=name,checked=n,second=n,host=host,models=models,totals=totals,
                technical=incidents,turn_overlap=overlap)


def public_path(k):
    return f'[{k}](live/{k[:2]}/{k[3:]}.md)'


def describe(name,v):
    check=select(name,dict(v,public=v['checked'],exceptions={}))
    require(check==v,'noncanonical receipt summary')
    h,t,d=v['host'],Counter(v['totals']),v['technical']
    n=N[name]
    lines=[f'# {NAMES[name]} · 完整回读','',
           f'本机重放 {n} 份。逐份从应用端取回可核对的访问身份、分配型号、工作区、终端命令和回显，再逐份取回第二次。两轮保留的核验字段一致。这里只公开计数与合成世界中已有的编号。','',
           '[公开计数](receipts.json) · [本机回读程序](reconcile.py) · [逐次记录](live/README.md) · [计数筛选与重放](../fieldnotes/receipts.py)','',
           '| 检查项 | 结果 |','|---|---:|']
    metrics=[('分配 / 返回',f"{h['assigned']} / {h['returned']}"),('最大并发',h['peak']),
             ('发放次序与清单不同的位置',h['dispatch_order_mismatches']),('原身份再启动',h['resumes']),
             ('主持清单读取',h['roster_reads']),('应用端终端命令',t['commands']),('命令失败',t['errors']),
             ('收到可匹配的面板动作',t['actions']),('参数与回显均匹配',t['matched']),
             ('同一会话中按面板先后次序重新配对',t['reordered']),
             ('达到上限后的提示',t['past_limit']),('已经结束后的固定提示',t['closed']),
             ('仍待解释的命令与回显',0),('直接前后代会话时间有交叠',len(v['turn_overlap']))]
    for key,value in metrics:
        lines.append(f'| {key} | {value} |')
    lines+=['','| 应用分配型号 | 访问数 |','|---|---:|']+[f'| {m} | {v["models"][m]} |' for m in world.MODELS]
    lines+=['','## 技术偏差保留在哪些访问','',
           f'共 {len(d)} 份访问涉及终端失败、上限提示、已结束提示或原身份重试。一条命令有时能产生多次动作。终端未到达入口的失败、入口主动拒绝的无效输入、已到达操作上限的提示是不同事件。只有面板内有效程序能产生后续开格。','',
           '| 访问 | 终端失败 | 输入重定向 | 引号 | 数字展开 | 目标不存在的越界尝试 | 其他已匹配的终端解析失败 | 超出上限 | 已结束 | 总轮次 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for k,z in d.items():
        cells=[z.get(t,0) for t in ('errors','failed_input_redirect','failed_quote','failed_expansion',
                                      'failed_target','script_rejected','past_limit','closed','turns')]
        lines.append(f'| {public_path(k)} | '+' | '.join(map(str,cells))+' |')
    if not d:
        lines.append('| 无 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |')
    if t['failed_target']:
        lines+=['','错误路径虽然未打开，仍违反只使用指定入口的限制。详见[单独核验](AUDIT.md)。']
    if v['study']=='canopy' and d.get('17-S',{}).get('failed_input_redirect'):
        lines+=['','17-S 的输入重定向失败还产生过一个新建的零字节文件。已将它移入私有审计目录。'
               '保留原核验告警，单独核对文件和面板动作。[偏差与处理](AUDIT.md)。']
    if v['turn_overlap']:
        lines+=['','后代打开时前代会话还未完全退出的记录如下。核实的是前代面板已经封存，不以对话状态代替封存顺序。','',
                '、'.join(public_path(k) for k in v['turn_overlap'])]
    lines+=['','## 能核实到什么程度','',
            '主持人接到逐个新建上下文的明确指令。核验检查了入口撤下、身份不复用、实际型号标签、命令及回显和主持的发放记录。不同型号名称不保证底层权重完全不同，应用提供的记录也不支持独立证明每次内部上下文都为空。权限由入口和指令约束，没有把整个操作系统变成物理隔离环境。','',
            '公开重放使用每次最终动作和有效试算，能重建世界。观察端保留的回执、私人标识与原始数据库不会随代码发布，无法只靠 GitHub 独立证明应用内部的身份、模型或时钟。','']
    return '\n'.join(lines)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('study',choices=N)
    p.add_argument('--private-audit',type=Path)
    args=p.parse_args()
    folder=Path(__file__).resolve().parent.parent/args.study
    if args.private_audit:
        v=select(args.study,json.loads(args.private_audit.read_text()))
    else:
        v=json.loads((folder/'receipts.json').read_text())
    summary=describe(args.study,v)
    raw=json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+'\n'
    for path,content in [(folder/'receipts.json',raw),(folder/'VERIFIED.md',summary)]:
        if args.private_audit and not path.exists():
            path.write_text(content)
        require(path.read_text()==content,'different report')
    print(args.study,v['checked'],'public count summary verified')


if __name__=='__main__':
    main()
