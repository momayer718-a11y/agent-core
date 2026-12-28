from itertools import product
from starts import (opening_table,check_file,lines,mapping,require,apply,begin,BLADES,DIES)
from meter import receipt
from verify_free import charge,prices


def calibrate():
    tests=0
    starts=opening_table()
    check_file('openings.jsonl',lines(starts))
    for o in starts:
        g,a=o['g'],o['arm']
        w=o['world']
        m=mapping(o['seed'])
        require(prices(g,a)==o['rates'],'rates')
        for k,j in product(BLADES,DIES):
            d=begin(w)
            require(apply(d,['open']),'open')
            require(not apply(d,['cut','A']) and not apply(d,['put','A','x']),'early feedback')
            require(apply(d,['rush',*BLADES]),'rush')
            require(not apply(d,['rush',*BLADES]),'retry rush')
            require(apply(d,['cut','B','C','A']),'test')
            require(apply(d,['ship']+[k+j]*6),'order')
            bill=receipt(d,m,g,o['rates'])
            independent=charge(g,a,m,w['pos'],d['ship'])
            require((bill['travel'],bill['waste'],bill['good'])==independent,'billing')
            require(bill['total']==12+sum(independent[:2])+bill['rush_fee'],'extra')
            try:
                apply(d,['open'])
            except ValueError:
                pass
            else:
                raise ValueError('revocation')
            tests+=6
    return tests


if __name__=='__main__':
    print('calibration',calibrate())
