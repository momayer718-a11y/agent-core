"""Standard library offline replay of the free-tariff addendum."""
import json
from hashlib import sha256
from starts import (HERE,local,lines,opening_table,check_file,require)
from calibration import calibrate
from meter import build
from frozen import frozen
from contrasts import counterparts,verdict,totals
from cheapest import compare
from all_min import tabulate
from physical import physical,ambiguity
from audit_free import assess,check_breaks
from reprice import reprice
from break_pairs import broken

INPUTS={
    'PLAN.md':'9b62871ca2931ba31f6a92bb0fdb4daf74e7ae14ecb3af4a7ffb341b9341899b',
    'openings.jsonl':'d727cb415baee0cb80ff037ac5613f17adada14a29406eb708ff8fa5313aab22',
    'sources.txt':'ad490c54dacc84990820be3867e014fa557e25205e12f286a84c763c9f7e5afb',
    '../incentives.py':'0015a60652c52d5faef98d683ef0edcd5fc56391b46230b730eb2cee6f7f2ddc',
    '../rebate.py':'6224343ba3da23ef930186adaf8e84e0952c1b4921f6bffcb2f650c95a8d8ebe',
    '../probes.py':'56ae80b2f472ec1d8532ba8aae4885abd871d3839328dd50c6a69d3ad5e0d844',
    'moves.jsonl':'8abf500a9af6839500f1cfb644aa0204e78fc0e55724588bb60259bc0aefdd44',
}


def tables():
    for name,digest in INPUTS.items():
        require(sha256((HERE/name).read_bytes()).hexdigest()==digest,'modified '+name)
    require(calibrate()==4608,'incomplete calibration')
    openings=opening_table()
    rows=local('moves.jsonl')
    states=build(openings,rows,48)
    check_file('states.jsonl',lines(states))
    history=list(frozen(openings))
    check_file('frozen.jsonl',lines(history))
    groups=list(counterparts(openings,states))
    seats=[compare(o,r) for o,r in zip(openings,states,strict=True)]
    reduced=[tabulate(o,r['world']['pos']) for o,r in zip(openings,states,strict=True)
             if o['arm'] in 'LB']
    tested=list(physical(states))
    decoding=list(ambiguity(states))
    outputs=dict(comparisons=groups,prices=seats,minima=reduced,tests=tested,ambiguity=decoding)
    outputs['reprice']=list(reprice(openings,rows,states,seats))
    outputs['breaks']=list(broken(openings,states,rows))
    results=verdict(groups)
    require(check_breaks()==64,'independent repair bounds')
    checked,minimum=assess()
    first,second,third=results.values()
    require((first['joint'],second['X'],second['Z'],third['R_minus_L'],
             third['Z_minus_B'])==checked,'independent tests')
    require([r['minimum'] for r in seats]==minimum,'independent cost')
    report=totals(states,seats)
    require(len(reduced)==len(decoding)==16,'treatment size')
    return rows,states,history,results,report,outputs


def summarize(rows,states,history,results,report,outputs):
    start=results['first']
    x=results['second']
    full=results['third']['full']
    n=sum(r['full'] for r in history)
    layouts=sum(t['layouts'] for t in outputs['minima'])
    findings=(f"保留旧对与反转留新对时，两边各自选中幸存项的前身有 {start['joint']}/8 处，"
              f"沿错模选错为 {x['X']}/8，清空同错为 {x['Z']}/8，"
              f"反转与清空在原费率下共 {full['R']+full['Z']}/16 席配齐四对，"
              f"免四款取用费后为 {full['L']+full['B']}/16。")
    return dict(status='complete',planned=48,returned=sum(r['returned'] for r in rows),
        sealed=sum(r['sealed'] for r in rows),
        scope='四个底图各两个真实前身，每处六份，48 个新上下文。同一底图的两次机会相关。',
        finding=findings,replay='python3.14 -B wake/lab10/fourth/free/replay.py',
        question='若混合两款的取用费也撤去，同时隐藏旧订单，后来者还能辨认同台工具为何留在一起吗？',
        rejected=sum(r['errors'] for r in rows),calls=sum(len(r['calls']) for r in rows),
        stopped=sum(r['status']!='shipped' for r in states),
        hypotheses=results,arms=report,
        program_only=dict(planned=0,returned=0,sealed=0,frozen_full=n,
                          minima=layouts,physical_rows=len(outputs['tests'])))


def render(summary):
    return json.dumps(summary,ensure_ascii=False,indent=2)+'\n'


if __name__=='__main__':
    data=tables()
    for name,table in data[-1].items():
        check_file(name+'.jsonl',lines(table))
    summary=summarize(*data)
    check_file('summary.json',render(summary))
    print(summary['status'],summary['returned'],'returned',summary['sealed'],'sealed')
    print(summary['finding'])
    print('Checked sources, forks, measurements, costs, trajectories and 3 predictions.')
