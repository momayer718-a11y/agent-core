"""Time-aligned examples from the two removal experiments."""
from pathlib import Path
from xml.etree import ElementTree

from audit import check, track
from fading import fly
from single import render

LABELS = 'ABCDEFG'
HEADER = 'case,t,speed,a,hits,'+','.join(f'{j}_gap,{j}_brake' for j in LABELS)


def series(name, n, d, state, letters, limit, free='', start=0):
    a, lanes = state
    off = tuple(j for j, ch in enumerate(letters) if ch in free)
    ref, loop, _, _ = track(n, d, a, lanes, 'fading', off)
    u = fly(n, d, state, sum(1 << j for j in off))
    check(u.length() == len(loop) and u.path == tuple((b, z) for b, _, z in ref),
          name)
    result = []
    speed = 3
    for t in range(start, limit+1):
        if not a:
            break
        velocity = 3 if a > 1 else 2
        places = dict(zip(letters, lanes))
        hits = ''.join(ch for ch in letters if places[ch][0] == 0)
        values = [q for ch in LABELS for q in places.get(ch, ('', ''))]
        result.append((name, t, speed, a, hits, *values))
        new = []
        for ch, (x, b) in places.items():
            x = (x+int(not b)-velocity) % n
            new.append((x, d if not x and ch not in free else max(0, b-1)))
        a = d+1 if any(not x for x, _ in new) else a-1
        speed = velocity
        lanes = tuple(new)
        if not a and t < limit:
            fields = dict(zip(letters, lanes))
            values = [q for ch in LABELS for q in fields.get(ch, ('', ''))]
            result.append((name, t+1, speed, a, '', *values))
    for i, r in enumerate(result):
        if r[3]:
            j = i if i < len(ref) else len(ref)-len(loop)+(i-len(ref)) % len(loop)
            b, _, z = ref[j]
            expected = tuple((r[5+2*LABELS.index(ch)], r[6+2*LABELS.index(ch)])
                             for ch in letters)
            check((b, z) == (r[3], expected), (name, i))
        else:
            check(i == len(ref) and not loop, (name, i))
    return result, u.life()


def traces():
    rows = []
    t0 = (3, ((0, 2), (4, 0), (5, 0), (9, 0)))
    check(fly(10, 2, (3, ((2, 0), (6, 0), (7, 0), (1, 0)))).path[1] == t0,
          'ten-cell origin')
    names = [('intact', '', -1), ('loss', '', -1), ('free_C', 'C', 8),
             ('free_D', 'D', 13), ('free_CD', 'CD', 8)]
    for name, free, life in names:
        pre, _ = series(name, 10, 2, (3, ((0, 2), (4, 0), (3, 0), (7, 0))),
                        'ABCD', 0, start=-4)
        check(pre[-1][3:13] == (3, 'A', 0, 2, 4, 0, 5, 0, 9, 0), name)
        rows.extend(pre[:-1])
        letters = 'ABCD' if name == 'intact' else 'ACD'
        init = (3, tuple(t0[1][LABELS.index(j)] for j in letters))
        post, observed = series(name, 10, 2, init, letters, 23, free)
        check(observed == life, (name, observed))
        rows.extend(post)
    # Twenty cells. Letters C,D,E,F,G stand for initial gaps 1,5,9,13,17.
    for free, life in [('', -1), ('CDEFG', -1), ('C', -1), ('D', -1),
                       ('E', -1), ('F', 56), ('G', 58)]:
        init = (9, ((0, 8), (1, 0), (5, 0), (9, 0), (13, 0), (17, 0)))
        data, observed = series('pool_'+(free or 'normal'), 20, 8, init,
                                'ACDEFG', 60, free)
        check(life == observed, (free, life, observed))
        rows.extend(data)
    return rows


def graphic(rows):
    data = {(r[0], r[1]): r for r in rows}
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="412" viewBox="0 0 1080 412">',
             '<title>十格环上每拍与甲相遇的珠</title>',
             '<desc>撤走 B 后第三拍甲减速，C 和 D 开始交替。若 C 不刹，第八拍脱开。</desc>',
             '<rect width="1080" height="412" rx="16" fill="#f6f8f7"/>',
             '<g font-family="sans-serif" fill="#132d39">']

    def label(x, y, value, size=18, anchor='start', color='#132d39', bold=400):
        parts.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
                     f'font-weight="{bold}" fill="{color}">{value}</text>')

    def position(t):
        return 219+(t+4)*50

    label(32, 44, '同一段过去，三种后续', 26, bold=700)
    label(32, 76, '字母表示这一拍与甲同格的珠。空点表示没有相遇。', 17)
    parts.append('<rect x="544" y="126" width="50" height="212" rx="8" fill="#fce6bf"/>')
    parts.append('<path d="M444 123V338" stroke="#617984" stroke-width="2" stroke-dasharray="5 5"/>')
    label(32, 115, '相对拍数', 16)
    for t in range(-4, 13):
        label(position(t), 115, str(t), 16, 'middle')
    colors = dict(A='#385773', B='#385773', C='#007362', D='#007362')
    for name, caption, y in [('intact', '保留 B', 155), ('loss', '撤走 B', 211),
                             ('speed', '撤后甲走几格', 261), ('free_C', '撤 B，且 C 不刹', 311)]:
        label(32, y+6, caption)
        for t in range(-4, 13):
            x = position(t)
            row = data.get((name if name != 'speed' else 'loss', t))
            if row is None:
                continue
            hit = row[4]
            if name == 'speed':
                label(x, y+6, row[2], 18, 'middle',
                      '#894009' if t == 3 else '#506775', 700 if t == 3 else 400)
            elif not row[3]:
                label(x, y+6, '断', 20, 'middle', '#aa3529', 700)
            elif hit:
                parts.append(f'<circle cx="{x}" cy="{y}" r="17" fill="{colors[hit]}"/>')
                label(x, y+6, hit, 18, 'middle', '#ffffff', 700)
            else:
                parts.append(f'<circle cx="{x}" cy="{y}" r="3" fill="#96a9b0"/>')
    label(32, 379, '第 0 拍末撤走 B。第 3 拍甲少走一格，第一次遇到 C。若 C 不刹，第 7 拍它赶不上，第 8 拍离合器脱开。', 17)
    parts += ['</g>', '</svg>']
    svg = '\n'.join(parts)+'\n'
    ElementTree.fromstring(svg)
    return svg


if __name__ == '__main__':
    rows = traces()
    Path('examples.csv').write_text(render(rows, HEADER), encoding='utf-8')
    Path('contacts.svg').write_text(graphic(rows), encoding='utf-8')
