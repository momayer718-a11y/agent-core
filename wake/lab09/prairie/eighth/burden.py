"""Numerical Hellinger bounds for independent stationary five-tick records."""
import csv
import sys
from decimal import Decimal, localcontext, ROUND_CEILING
from itertools import groupby
from pathlib import Path


def bounds(precision=65):
    with Path(__file__).with_name('flashes.csv').open() as f:
        data = list(csv.reader(f))[1:]
    yield ['n','k','one_minus_affinity','necessary_90','sufficient_90']
    with localcontext() as ctx:
        ctx.prec = precision
        for key,rows in groupby(data,lambda row:row[:2]):
            loss = sum((Decimal(r[-3]).sqrt()-Decimal(r[-2]).sqrt())**2 /
                       (2*Decimal(r[-1])) for r in rows)
            ratio = lambda x: (Decimal(x).ln()/(1-loss).ln()).to_integral_value(rounding=ROUND_CEILING)
            yield key+[format(loss,'.13E'),int(ratio('0.6')),int(ratio('0.2'))]


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows(bounds())
