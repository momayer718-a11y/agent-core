"""Static illustrations from the public trajectories."""
from html import escape
from math import hypot
from delay import history

INK, GRAY, RULE = '#132f40', '#435e6e', '#bdcbd3'
BLUE, GOLD = '#006e78', '#a14309'
SEA, SUN, CLOUD = '#dcf4f0', '#ffead5', '#f1f5f7'


class Panel:
    def __init__(self, width, height, title, desc):
        self.raw = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
                    f'width="{width}" height="{height}" role="img">',
                    f'<title>{escape(title)}</title><desc>{escape(desc)}</desc>',
                    '<g font-family="PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif" '
                    'text-anchor="middle">']
        self.rect(0, 0, width, height, 'white', 0)

    def rect(self, x, y, w, h, color, r=9):
        self.raw.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{color}"/>')

    def label(self, x, y, text, size=20, color=INK, weight=500, align='middle'):
        self.raw.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{align}" '
                        f'font-weight="{weight}" fill="{color}">{escape(str(text))}</text>')

    def line(self, x1, y1, x2, y2, color=RULE, width=2):
        self.raw.append(f'<path d="M{x1},{y1} L{x2},{y2}" stroke="{color}" '
                        f'stroke-width="{width}" stroke-linecap="round" fill="none"/>')

    def arrow(self, p, q, color):
        a, b = p
        c, d = q
        length = hypot(c-a, d-b)
        x, y = (c-a)/length, (d-b)/length
        u, v = c-28*x, d-28*y
        points = [(u,v), (u-17*x-10*y,v-17*y+10*x), (u-17*x+10*y,v-17*y-10*x)]
        pts = ' '.join(f'{j:.2f},{k:.2f}' for j,k in points)
        self.raw.append(f'<polygon fill="{color}" points="{pts}"/>')

    def svg(self):
        return '\n'.join(self.raw+['</g>', '</svg>', ''])


def picture():
    t = Panel(1060, 636, '两个都只剩一层的清晨',
              '同一循环，第六天横管只剩一层，乙走右上、横管、左下。第九天左上只剩一层，乙改走左路。')
    states, path, gaps, mu, _ = history(9, 9, -37, 20, (6,9,6,9,9))
    assert path == 'RRL'+'RRRRRQRRL' and mu == 3
    t.line(530, 27, 530, 374)
    for center, day, route, color, bg, caption in [
            (265, 6, 'SRLT', BLUE, SEA, '横穿  Q'),
            (795, 9, 'SLT', GOLD, SUN, '绕行  L')]:
        t.label(center, 40, f'循环第 {day} 天    ·    {caption}', 27, color, 700)
        h = states[mu+day-1]
        ports = {'S':(center, 91), 'L':(center-163, 208),
                 'R':(center+163, 208), 'T':(center, 325)}
        for k, ends, (dx, y) in zip('abcdx', ('SL','SR','LT','RT','RL'),
                                     [(-83,151),(83,151),(-83,265),(83,265),(0,208)]):
            used = ends in route
            p, q = (ports[e] for e in ends)
            t.line(*p, *q, color if used else RULE, 8 if used else 4)
            if used:
                t.arrow(p, q, color)
            z = h['abcdx'.index(k)]
            thick = z == 1
            t.rect(center+dx-32, y-18, 64, 36, color if thick else bg if used else CLOUD)
            t.label(center+dx, y+7, f'{k}  {z}', 21,
                    'white' if thick else color if used else GRAY, 700)
        for name, (x,y) in ports.items():
            t.rect(x-21, y-21, 42, 42, INK, 21)
            t.label(x, y+8, name, 21, 'white', 700)
        sign = '<' if day == 6 else '>'
        t.label(center, 381, f'横管代价 {h[4]}   {sign}   横穿可省的代价 {gaps[mu+day-1]}/6',
                21, color, 600)
    t.line(36, 403, 1024, 403)
    for j, label in enumerate(['循环日','横管 x','左上 a','乙走法']):
        t.label(114, 443+44*j, label, 21, GRAY, 600)
    for i, z in enumerate(states[mu:]):
        x = 226+93*i
        if i in (5,8):
            t.rect(x-38, 415, 76, 174, SEA if i == 5 else SUN)
        for j, value in enumerate([i+1, z[4], z[0], path[mu+i]]):
            strong = (i == 5 and j in (1,3)) or (i == 8 and j in (2,3))
            t.label(x, 443+44*j, value, 23 if strong else 21,
                    (BLUE if i==5 else GOLD) if strong else (GRAY if not j else INK),
                    700 if strong else 500)
    t.label(530, 619, '线旁为清晨层数。当天走过的段次晨回到 9 层，没走的少一层。第 9 天后回到第 1 天。',
            18, GRAY)
    return t.svg()



def clocks():
    from delay import quote, step, updates
    from audit import clockworld, horizon, rows
    t = Panel(1160, 798, '九种开局最多一起撑过 19 天',
              '上方按天枚举所有预排表可到达的未断状态集合。下方举一张安全到第 19 天的表，'
              '显示不同开局下横管每晚的剩余厚度。')
    e = list(rows('delay.tsv'))[46]
    H, q, r, loop = clockworld(e)
    assert (H, q, r) == (9, 9, (0,-38,20,0,0))
    ns = horizon(H, q, r, loop, False)+[0]
    assert len(ns)==21
    t.label(30, 40, '把所有预排方式都算进去', 26, INK, 700, 'start')
    t.label(30, 73, '每根柱子表示当天结束后，九种开局的横管都没断时，还能得到多少个不同的状态集合。', 19, GRAY, 500, 'start')
    x0 = 141
    t.line(x0-22, 265, 1120, 265)
    t.label(83, 297, '天数', 17, GRAY)
    for d in range(1, 21):
        x = x0 + 50*(d-1)
        h = max(2, round(ns[d]*141/max(ns))) if ns[d] else 0
        if h:
            t.rect(x-17, 265-h, 34, h, BLUE, 2)
        if d in (1,5,8,10,12,14,16,19,20):
            t.label(x, 254-h, f'{ns[d]:,}', 17 if d != 20 else 21,
                    BLUE if d != 20 else GOLD, 700)
        t.label(x, 297, d, 18, GRAY)
    t.line(30, 326, 1130, 326)
    t.label(30, 368, '其中一张能撑到第 19 天的表', 26, INK, 700, 'start')
    t.label(30, 402, '每行从原循环的不同一天开始，数字是当晚横管剩下的层数。第 20 天即使免费，第一行也会断。', 19, GRAY, 500, 'start')
    costs = [0]*3+[4]*4+[0]*13
    t.label(70, 442, '天数', 17, GRAY)
    t.label(70, 471, '代价', 17, GRAY)
    for d, k in enumerate(costs):
        x = x0+50*d
        t.label(x, 442, d+1, 18, GRAY)
        t.label(x, 471, '2/3' if k else '0', 18, GOLD if k else GRAY, 600)
    for j, h in enumerate(loop):
        y = 503 + 32*j
        t.label(70, y+6, '起点 '+str(j+1), 17, GRAY)
        for d, k in enumerate(costs):
            x = x0+50*d
            left, through, gap, _ = quote(h, -38, 20)
            if not j and d==19:
                assert h == (6,9,6,9,1) and gap == -2
            h = step(h, through if gap > k else left, *updates(H, q))
            n = h[4]
            assert n or (d==19 and not j)
            shade = (GOLD if not n else SUN if n==1 else
                     ['#ecf5f4','#e0f0ed','#d3ebe7','#c5e6e0','#b1ded7','#9ed8ce',
                      '#8acfc3','#76c5b9'][n-2])
            t.rect(x-23, y-14, 46, 28, shade, 4)
            t.label(x, y+6, n, 18, 'white' if not n else GOLD if n==1 else INK,
                    700 if n <= 1 else 500)
    return t.svg()


def figures():
    return {'two_days.svg': picture(), 'clocks.svg': clocks()}
