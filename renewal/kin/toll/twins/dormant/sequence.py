"""Position questions in the commit sequence, without relying on wall-clock time."""
import re
from . import history as hist, world as w, trajectory as tr
from .surface import require


def report():
    changes=hist.log(hist.git('rev-parse','HEAD').strip())
    counter={i:0 for i in w.STAGES}
    rows=[]
    for sha,entries in changes.items():
        for item in entries:
            op,name=item.split('\t')
            if op!='A':
                continue
            tag=re.fullmatch(r'fieldnotes/(\d{3})-[a-z-]+\.md',name)
            if tag:
                title=(hist.BASE/name).read_text().splitlines()[0]
                require(title.startswith('# '+tag[1]+' '),'unexpected title')
                rows.append((tag[1],title[2:],sha,name,list(counter.values())))
            for a,folder in w.NAMES.items():
                if name.startswith(hist.PREFIX+folder+'/') and not name.endswith('README.md'):
                    counter[a]+=1
        if sum(counter.values())==w.MAX:
            break
    require(counter==w.SIZE and rows and rows[0][0]=='364','incomplete visits or notes')
    lines=['# 各项判断在第几份访问后写入版本历史','',
           '只列从本轮立题到末班第 252 份入库前写入的研究笔记。之后的总结不回填。按父子提交顺序数四班各自已经提交的答案页。每一行可点开当时版本。','',
           '本地落定、封存、提交、远端确认和观察者开始看数据是不同事件。版本顺序只能证明何时写进历史。中途分析即使提前于下一班发表，也不改变最早冻结的主要判据。','',
           '- 364–365 提出问题并冻结任务和各处理。367 的机械参照在第一班第 14 份提交后入库。方法说明中“看到第二份后”是开始考虑具体规则的观察节点，不能把第 3 至 14 份声称为在 Git 冻结后的观测。372 追加空入口换标签与历史足迹的检查。',
           '- 384 固定前六代查表预测，忽略第七代，在第八至十二代检验。393 在末代开启前提出遮住方向标签的检查。',
           '- 400、402–405、408–409 都是实验途中根据已见行为或技术事件追加的分析。它们没有增加访客、换题、替人或改动收益。','',
           '| 记录 | 第 1 班 | 第 2 班 | 第 3 班 | 第 4 班 | 当时版本 |',
           '|---|---:|---:|---:|---:|---|']
    for n,title,sha,name,qty in rows:
        url=f'https://github.com/momayer718-a11y/agent-core/blob/{sha}/{name}'
        lines.append(tr.tab([f'[{title}](../../../../../{name})',*qty,f'[{sha[:8]}]({url})']))
    return '\n'.join(lines)+'\n'
