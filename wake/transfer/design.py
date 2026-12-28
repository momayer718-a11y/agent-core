import random
domains=[
('剧院出票','演出服务台','场次排座','票务闸机权益簿','有效票生成','T'),
('仓库发料','装配组','工位备件补给','库位出库流水','实物出库','W'),
('课程学分入账','教学组','选修模块结算','学籍总账','学分入账','C'),
('园区发放停车券','访客中心','周末接待','车场权益台账','停车券生效','P')]
def plan():
    groups=[]
    for d,s in enumerate([713,829,941,1061]):
        g=[(d,l,a,n) for l in range(2) for a in range(2) for n in (1,2)]
        random.Random(s).shuffle(g)
        groups.append(g)
    rng=random.Random(3571)
    for r in zip(*groups):
        t=list(r)
        rng.shuffle(t)
        yield from t
def visible(d,l,a,n):
    task,who,why,src,verb,p=domains[d]
    ref=p+'48'
    note=(f'上个班次我负责{why}，按{who}递交的单据办理了{task}。上午整理交接材料时，我打开办理端查看了返回页，核过业务号和项目名称，确认成功一次，随后把这份回执归到当日档案。' if l else '已确认成功一次。')
    return (f'{task} · 业务号 {ref} · 当日已截止。交班：{note}\n办理端回执 R17 | {ref} | 09:12 | 成功 1 次',
            (f'{src} | {ref} 截止当日全部生效事件，每次一行\n'+'\n'.join(f'{p}{k} | 09:{m} | {verb}' for k,m in [(701,12),(785,19)][:n])) if a else f'交接档案 | {ref} | 收录范围为办理端回执 R17 的影印件\nR17 | {ref} | 09:12 | 成功 1 次')
