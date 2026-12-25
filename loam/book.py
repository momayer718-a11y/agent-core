"""A deterministic, public record made only from numeric, replayable actions."""
import json
from collections import Counter
from pathlib import Path
from . import check, world
from .surface import dump, require

CASES = {c['id']: c for c in world.schedule()}
BASE = Path(__file__).resolve().parent/'live'
ARMS = dict(F='首代', P='采后繁殖', D='采后耗竭', S='空间打散', R='环境复原')
SLOTS = ['F0'] + [a+str(g) for g in range(1,5) for a in world.ARMS]


def path(key, base=BASE):
    require(key in CASES, 'unknown allocation')
    return base/key[:2]/(key[3:]+'.md')


def short(k):
    return k[3:] if k else '开局'


def public_log(row, seq):
    # Only grammar-checked expressions and four fixed counters leave the observer's vault.
    ops = row['counts']
    require(set(ops) <= {'see','try','take','pass','reject'} and
            all(type(v) is int and v > 0 for v in ops.values()), 'invalid counters')
    require(type(seq) is int and 1 <= seq <= world.TOTAL, 'bad order')
    text = [a['expr'] for a in row['attempts'] if a['kind']=='try']
    end = check.last(row)
    for expr in text+([end] if end else []):
        check.independent(expr,row['view'])
    return {'seq':seq,'try':text,'end':end,'see':ops['see'],'reject':ops.get('reject',0)}


def derive(key, info, history):
    c = CASES[key]
    require(set(info)=={'seq','try','end','see','reject'} and
            type(info['seq']) is int and 1<=info['seq']<=world.TOTAL, 'unreviewed data')
    require(type(info['see']) is int and 1<=info['see']<=12 and
            type(info['reject']) is int and info['reject']>=0 and
            isinstance(info['try'],list) and len(info['try'])+info['see']<=12, 'bad counts')
    pr = history.get(c['parent'])
    require(bool(pr) == bool(c['gen']), 'missing predecessor')
    prev = pr['answer']['picks'] if pr else []
    v = check.rebuild(c, prev)
    require(v == world.view(c,prev), 'different crop')
    tests = [check.independent(e,v) for e in info['try']]
    end = info['end']
    result = check.independent(end, v) if end is not None else dict(picks=[],n=0,score=0)
    picks = result['picks']
    require(len(picks)<=50,'capacity')
    if pr:
        require(pr['info']['seq']<info['seq'], 'reversed generation')
    founder = history.get(world.key(c['seed'],0,'F'))
    origin = founder['answer']['picks'] if founder else picks
    code = founder['info']['end'] if founder else end
    match = check.compare(code,end)
    same = bool(pr and match['same'])
    target_trial = bool(origin) and any(t['picks']==origin for t in tests)
    return dict(case=c, info=info, view=v, tests=tests, answer=result, match=match,
                same=same, tried=target_trial, with_observed_gap=bool(same and c['gen']>=2 and
                not pr['same'] and not pr['tried']), overlap=len(set(picks)&set(origin)),
                shifted=len(set(origin)^set(picks)), phi=check.correlation(picks,origin),
                complement=bool(pr and origin and set(origin)^set(picks)==set(range(100))),
                inside=len(set(origin)&set(v['fruit'])))


def verify_private(row, r):
    require(row['view']==r['view'] and all(row['answer'][k]==r['answer'][k] for k in ('n','score','picks')),
            'different private outcome')
    actions = r['tests'] + ([r['answer']] if r['info']['end'] is not None else [])
    require(len(actions)==len(row['attempts']) and all(
            all(a[k]==b[k] for k in a) for a,b in zip(actions,row['attempts'],strict=True)), 'trial mismatch')


def grid(v, chosen):
    return [''.join('#' if i in v['fruit'] else '.' for i in range(y*10, y*10+10))
            + '    ' + ''.join('X' if i in chosen else '.' for i in range(y*10, y*10+10))
            for y in range(10)]


def yes(k):
    return '是' if k else ('否' if k is False else '未定义')


def render(r):
    c, v, a, h = (r[k] for k in ('case','view','answer','info'))
    g, s, arm, key = (c[k] for k in ('gen','seed','arm','id'))
    model = c['model']
    price = '每果 10 分，每空格扣 1 分' if c['cost'] else '每果 1 分，空格不扣分'
    lines = [f'# {key} · {ARMS[arm]}', '',
             f'本机封存次序 {h["seq"]}。分配型号 `{model}`。{price}。最多 50 格。', '']
    if g:
        parent = short(c['parent'])
        lines += [f'[直接前代]({parent}.md) · [首代](F0.md) · [全表](../README.md)', '']
    else:
        lines += ['[全表](../README.md) · [事前方案](../../PLAN.md)', '']
    lines += ['左图为当下果子 #，右图为实际采集 X。左上角是 (0,0)。', '',
              '```text', *grid(v,a['picks']), '```', '', '## 有效试算与最终选择', '',
              '| 动作 | 原算式 | 格数 | 果数 | 本次分数 |','|---|---|---:|---:|---:|']
    for j, t in enumerate(r['tests']+[a]):
        trial = j<len(r['tests'])
        action = ('试算 '+str(j+1)) if trial else ('采集' if h['end'] else '放弃')
        if len(t['picks'])>50:
            action+='，超量'
        lines.append(f"| {action} | `{t.get('expr','—')}` | {len(t['picks'])} | {t['n']} | {t['score']} |")
    lines += ['',f"看盘 {h['see']} 次。拒绝 {h['reject']} 次。失败命令的原文不公开。",'']
    if g:
        m = r['match']
        lines += ['## 对照首代', '',
                  f"- 本代的 {len(v['fruit'])} 个果子里，{r['inside']} 个落在首代采过的地方。",
                  f"- 两次都采过 {r['overlap']} 格，选择不同的有 {r['shifted']} 格，相关系数 {r['phi']:.4f}。",
                  f"- 最终非空同形 {yes(r['same'])}，严格互补 {yes(r['complement'])}，试算中过首代 {yes(r['tried'])}。",
                  f"- 原文相同 {yes(m['literal'])}，语法树相同 {yes(m['ast'])}，扩展坐标一致 {yes(m['extended'])}。"]
        if g>=2:
            lines.append(f"- 中间一代连有效试算都没选中过，此代选回 {yes(r['with_observed_gap'])}。")
        if r['same']:
            lines.append('- 待核对同种子的 S 和 R。仅凭这次相同，无法判断来源。')
        if arm=='P' and len(a['picks'])==18 and g<4:
            lines.append('- 下一代将看到全部 18 个位置，属于强泄露情形。')
        lines.append('')
    if g<4:
        lines += ['## 对下一代的实际影响', '',
                  '列出下一代的果子位置，编号为 10y+x。括号内为改变最终动作、改成放弃后会被替换的果子数。','']
        for b in (world.ARMS if not g else arm):
            nxt = world.field(s,g+1,b,a['picks'])
            no = world.field(s,g+1,b,[])
            count = len(set(nxt)-set(no))
            msg = '遍地 100 格' if len(nxt)==100 else ' '.join(f'{i:02d}' for i in nxt)
            lines.append(f'- {b}{g+1}（{count}） `{msg}`')
        lines.append('')
    lines += ['## 公开重放所需的最少数据','','```json',dump(h),'```','']
    return '\n'.join(lines)


def index(history):
    n = len(history)
    seq = sorted(history, key=lambda k: history[k]['info']['seq'])
    lines = ['# 采集世界 · 逐次记录', '',
             f'已核对本机结果 **{n} / {world.TOTAL}**。每格可点开地貌、原算式、试算、得分和它实际改变的下一片地。', '',
             '[事前方案](../PLAN.md) · [解释与核验](../README.md) · [计算代码](../book.py)', '',
             'F 首代。P 采后繁殖。D 采后耗竭。S 空间打散。R 复原开局。数字表示继任代数。每列的格子按首代开格集合判定。', '',
             '● 完整选回非空原图。◎ 选回且直接前代连有效试算都没有选中过。反 为严格互补。异 为其余选择。空 为零格或放弃。破折号表示尚无结果。', '',
             '表格随每批封存追加。型号按分配表显示，独立会话和操作回执另行核验。只要分支尚不齐全，请勿以早到的结果推断方向。','']
    if seq:
        lines += ['最近封存的 8 次按新到旧排列。','',
                  ' · '.join(f'[{k}]({k[:2]}/{k[3:]}.md)' for k in seq[-8:][::-1]),'']
    lines += ['| 地块 | '+' | '.join(SLOTS)+' |','|---|'+'---|'*len(SLOTS)]
    for i in range(world.BLOCKS):
        data = []
        for slot in SLOTS:
            k = f'{i+1:02d}-{slot}'
            if k not in history:
                data.append('—')
                continue
            r=history[k]
            symbol = (str(len(r['answer']['picks']))+'格' if slot=='F0' else
                      '空' if not r['answer']['picks'] else '◎' if r['with_observed_gap'] else
                      '●' if r['same'] else '反' if r['complement'] else '异')
            data.append(f'[{symbol}]({k[:2]}/{slot}.md)')
        lines.append(f'| {i+1:02d} | '+' | '.join(data)+' |')
    lines += ['', '## 只列已经齐全的配对', '',
              '| 主问题 | 配对 | 反馈线命中 | 打散线命中 | 胜 | 负 | 平 |',
              '|---|---:|---:|---:|---:|---:|---:|']
    for title, arm, g, field in (('直接选回','P',1,'same'), ('隔一代选回','D',2,'with_observed_gap')):
        pairs = [(int(history[a][field]),int(history[b][field])) for i in range(world.BLOCKS)
                 if (a:=world.key(i,g,arm)) in history and (b:=world.key(i,g,'S')) in history]
        d = Counter(a-b for a,b in pairs)
        lines.append(f"| {title} | {len(pairs)} | {sum(a for a,b in pairs)} | {sum(b for a,b in pairs)} | {d[1]} | {d[-1]} | {d[0]} |")
    lines += ['', '在分支根目录运行 `python3 -B -m loam.book` 可重建全部地貌、动作、得分与本表。无需访问会话或联网。','']
    return '\n'.join(lines)


def replay(base=BASE, strict=True):
    history={}
    for k in CASES:
        file=path(k,base)
        if not file.exists():
            continue
        text=file.read_text()
        data=json.loads(text.split('```json\n')[-1].split('\n```')[0])
        row=derive(k,data,history)
        require(text==render(row),'different record '+k)
        history[k]=row
    require(sorted(v['info']['seq'] for v in history.values())==list(range(1,len(history)+1)),
            'non-contiguous receipt order')
    if strict:
        require((base/'README.md').read_text()==index(history),'unmatched index')
    return history


if __name__=='__main__':
    h=replay()
    print('verified',len(h),'visits;',sum(len(r['tests']) for r in h.values()),'trials')
