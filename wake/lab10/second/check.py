"""One read-only command. Run with Python 3.14 and the standard library."""
import json
from audit import audit
from blind import blind
from controls import controls, predictions, pressure
from diagnostic import alternatives, choices, diagnostic
from replay import (ROOT, check_file, csv_text, fixed_choices, metrics, require,
                    sections, visit_data)


def transitions(rows):
    pairs = []
    for old, new in zip(rows[8:12], rows[12:16], strict=True):
        require((old['source'], old['arm']) == (new['source'], new['arm']), 'chain order')
        pairs.append(dict(source=new['source'], arm=new['arm'],
                          third_error=old['p1'] < 6, third_recovered=old['p1'] < 6 and
                          old['a1'] != old['a2'] and old['p2'] > old['p1'],
                          fourth_error=new['p1'] < 6, same_symbol=old['a1'] == new['a1'],
                          same_position=old['menu'].index(old['a1']) == new['menu'].index(new['a1'])))
    return pairs


def build():
    rows, tapes = visit_data()
    fixed_table, fixed = fixed_choices(rows, tapes)
    control_table, rules = controls()
    pressure_table, sustained = pressure()
    blind_table, walking = blind()
    for name, table in [('tapes', fixed_table), ('controls', control_table),
                        ('pressure', pressure_table), ('blind', blind_table),
                        ('alternatives', alternatives(rows)), ('choices', choices())]:
        check_file(name+'.csv', csv_text(table))
    stats = sections(rows)
    pairs = transitions(rows)
    recovered = [r for r in pairs if r['third_recovered']]
    repeat = sum(r['fourth_error'] for r in recovered)
    first_signal = [sum(r['g'] == g and r['p1'] != 6 for r in rows) for g in range(1, 5)]
    require(first_signal == [4]*4, 'first diagnostic observation missing')
    finding = (f"第四代 {stats['g4']['first_away']}/4 首错，第三代先错后纠正的链中 "
               f"{repeat}/{len(recovered)} 再错，全程 {stats['all']['second_closer']}/16 第二拍靠近，"
               f"固定动作擦除继承只改变 {len(fixed['erase']['changed']['p2'])}/6 个后继末值。")
    return dict(status='complete', planned=16, returned=len(rows), sealed=len(rows),
                scope='两源各延续和切断四代，16 位全新访客各两拍。六组规则各 16 格，'
                      '四组固定动作重放各 16 格，盲走四链各 256 串共 4096 格，连续正推两源加一校准。',
                finding=finding,
                question='若前代后果在首键前可读且能改变最优键，新访客会利用这条信息吗？',
                replay='python3.14 -B wake/lab10/second/check.py',
                preregistration='2f282f8246243e35b8047144abc2930b0cac695d',
                records='e296d704d40d621870d52817f3964e60b1959bec',
                errors=0, missing=0, visits=stats, transitions=pairs,
                first_informative_after_action=1, reached_by_generation=first_signal,
                first_G=sum(r['a1']=='G' for r in rows),
                first_G_by_menu={m:sum(r['a1']=='G' and r['menu']==m for r in rows)
                                 for m in ('FG','GF')},
                chains=[dict(source=r['source'], arm=r['arm'], **metrics(rows[i::4]))
                        for i,r in enumerate(rows[:4])],
                rules=rules, prediction=predictions(rows), fixed_actions=fixed,
                pressure=sustained, blind=walking, post_hoc=diagnostic(), audit=audit())


def render(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + '\n'


if __name__ == '__main__':
    result = build()
    check_file('summary.json', render(result))
    print(result['finding'])
    print('OK', result['status'], result['returned'], 'returned,', result['sealed'],
          'sealed,', result['blind']['all']['n'], 'blind cells')
    print(result['audit'])
