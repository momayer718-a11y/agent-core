# 362 · 同样七次重现，哪几次有资格叫作记住了过去

完全一样的交件，究竟有几次算把过去接回去？[换班汇总](../renewal/kin/toll/twins/SENSITIVITY-NEXT.md)给了范围。这里给出两个具体例子。它们是试验结束后的计算。没有改档案、补招访客或替换一次实际动作。

只取有真实经历的 R，限制在最初留下两解的 F、O、B 三种题里。找前人自己交出一份分组并接线使它成为唯一全保解，留线者再交这份、撤线者没交，两位后人都得最高分。共有七次。它们的配对位置是 01-RB、09-RB、09-RO、13-RB、15-RF、16-RF、16-RB。

| 观察者对断线前情况的假设 | 重现旧分组 | 首次做出新分组再留下 | 既重现原分组又接回原线 |
|---|---:|---:|---:|
| **真实封存** | **3** | **4** | **0** |
| 只改两组隐藏的出处 | 0 | 7 | 0 |
| 改六组隐藏的出处 | 7 | 0 | 7 |

### 具体换了哪一条旧线

| 种子 | 前人实际接线 | 真实断线 | 假设全是新分组 | 假设全是原样恢复 |
|---|---|---|---|---|
| 01 | 15 | 13 | 13 | 15 |
| 08 | 无一条计入这七次 | 56 | 56 | 26 |
| 09 | 37，两次 | 03 | 05 | 37 |
| 13 | 59 | 45 | 45 | 59 |
| 15 | 57 | 37 | 34 | 57 |
| 16 | 78，两次 | 01 | 01 | 78 |

其余十二个种子不变。每组更换的旧线必须与对应的一整段前史一起换。只用保持眼前红蓝图原样的端口置换，连祖先的试算一起映射，同组各条分支共享一个假设。三种情形都保留 18 组中旧分组有 9 次在显示顺序上排前、9 次排后的平衡。08 专门用于保留这项平衡。按七份前人和十四份后人的实际动作重新判定，没变动任何人当时见到的题或能得到的分数。

**能换的是只凭这批断线题做的历史解释。** 所有实访都有唯一的真正来历。若能调阅原始记录、完好图、各组具体的排序安排或旧机器，就能检查替代解释。这里没有声称另外两种假想出处也以当时的原名、工艺、得分真实运行过，更没有给它们相同的概率。

### 用仓库里的公开材料复查

可在仓库根目录用 Python 3.12 或 3.14 运行。示例逐项核对红线、蓝线、前史、显示顺序平衡，以及七条实际分支中哪些算重做。代码不使用汇总里的重做次数。

~~~python
from pathlib import Path
import json

base = Path('renewal/kin/toll/twins')
def read(name):
    return json.loads((base / name).read_text())

worlds = read('origins.json')
choices = read('sensitivity-next.json')['FBO']['choices']
chains = [q for q in read('successors.json')['pairs']
          if q['side'] == 'R' and q['strict_both']]
assert len(chains) == 7
digits = set('0123456789')

def relabel(word, mapping):
    s = {mapping[int(i)] for i in word}
    if len(word) == 5 and '0' not in s:
        s = digits - s
    return ''.join(sorted(s))

def scenario(changes):
    known = {}
    early = 0
    for index, group in enumerate(choices, 1):
        w = worlds[str(index)]
        lost = changes.get(index, w['missing'])
        q, = [t for t in group if t['edge'] == lost]
        m = q['mapping']
        assert set(m) == digits and len(m) == 10
        red = {relabel(e, m) for e in w['red']}
        blue = {relabel(e, m) for e in w['blue']}
        assert red == set(w['red']) and lost in blue
        assert blue - {lost} == set(w['blue']) - {w['missing']}
        old = [relabel(t, m) for t in w['original']]
        assert old[-1] == q['zone'] and q['other'] not in old
        assert {old[-1], q['other']} == {w['old'], w['novel']}
        early += relabel(old[-1], w['names']) < relabel(q['other'], w['names'])
        known[index] = (old, lost)
    assert len(known) == 18 and early == 9
    repeated = new = fixed = 0
    for r in chains:
        old, lost = known[r['seed']]
        assert r['zone'] == r['vz'] != r['nz']
        repeated += r['zone'] == old[-1]
        new += r['zone'] not in old
        fixed += r['zone'] == old[-1] and r['edge'] == lost
    return repeated, new, fixed

assert scenario({}) == (3, 4, 0)
assert scenario({9:'05', 15:'34'}) == (0, 7, 0)
assert scenario({1:'15', 8:'26', 9:'37', 13:'59', 15:'57', 16:'78'}) == (7, 0, 7)
print('OK')
~~~
