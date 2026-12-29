"""Read-only demonstration of the folded six-source case."""
import shop


def snapshot(record,tick):
    return [row for t,row in record['changes'] if t<=tick][-1]


def disturbances():
    # An observer can see two disturbances per source in the first lap.
    jobs,_ = shop.line(list(range(6))+list(reversed(range(6))),'work')
    return [[t for t in range(0,shop.LAP,3) if jobs[t][i]!=2] for i in range(6)]


def main():
    print('每个工位原本每三拍同时出两份。以下是第一圈有一份晚一拍的出发时刻。')
    for i,times in enumerate(disturbances()):
        print('工位',i,'   ',*times)
    regular = shop.run(True,3,'work')
    reset = shop.run(True,3,'reset')
    if regular['changes']!=reset['changes'] or regular['scores']!=reset['scores']:
        raise ValueError('different retained routing')
    print('回收台每次有导板退出时，按回收口 0 到 5 依次列出还可到达的箱。')
    for t,choices in regular['changes']:
        desc = '初始' if t<0 else f'{t:2d}拍'
        bins = [''.join(str(i) for i in range(6) if row>>i&1) for row in choices]
        print(desc,'  '.join(f'{x:6}' for x in bins),'留板',sum(map(len,bins)))
    print('第 36 拍强制恢复原车距后，退板过程不变。')
    print('后续 144 份夹具按投对、投错、废框计')
    for folded,where in ((False,'正序'),(True,'折返')):
        for points in (1,3):
            print(where,points,'点  ',*shop.run(folded,points,'work')['scores'][2])


if __name__=='__main__':
    main()
