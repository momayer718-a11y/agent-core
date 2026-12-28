"""Each entry in pairs.csv is the zero-based first row ID with that signature."""
import csv
import signal
from itertools import combinations
from study import edges, trace


def main():
    signal.alarm(300)
    rim = [i for i in range(36) if i//6 in (0,5) or i%6 in (0,5)]
    pairs = list(combinations(edges(6,6),2))
    rows = [[i,*e,*f] for i,(e,f) in enumerate(pairs)]
    header = ['id','u','v','x','y']
    with open('devices.csv','w') as file:
        table = csv.writer(file,lineterminator='\n')
        table.writerow(['device','unique','groups','largest'])
        for mode,positions in [('base',[0]),('leak',rim),('move',rim)]:
            for p in positions:
                name = mode+str(p)
                header.append(name)
                groups = {}
                for i,cuts in enumerate(pairs):
                    key = trace(6,6,cuts,40,p if mode=='move' else 0,
                                p if mode=='leak' else None)
                    group = groups.setdefault(key,[])
                    group.append(i)
                    rows[i].append(group[0])
                sizes = list(map(len,groups.values()))
                table.writerow([name,sizes.count(1),len(groups),max(sizes)])
    with open('pairs.csv','w') as file:
        table = csv.writer(file,lineterminator='\n')
        table.writerow(header)
        table.writerows(rows)


if __name__ == '__main__':
    main()
