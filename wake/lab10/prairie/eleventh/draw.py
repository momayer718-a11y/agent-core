"""Static diagrams of two individual trajectories from the recorded conditions."""
from html import escape
from pathlib import Path
import delay
import replay


INK, DIM = '#152f3e', '#536979'
SEA, BLUE, RED = '#006a5b', '#225b9d', '#b43e1c'
BG = '#fafbf8'
FONT = 'PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif'


class Drawing:
    def __init__(self, title, desc, height):
        self.shapes = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="{height}" '
            f'viewBox="0 0 1160 {height}" role="img" aria-labelledby="title desc">',
            f'<title id="title">{escape(title)}</title>',
            f'<desc id="desc">{escape(desc)}</desc>',
            f'<g font-family="{FONT}">'
        ]
        self.rect(0, 0, 1160, height, BG)
        self.rect(38, 33, 6, 75, SEA, 3)
        self.text(62, 61, title, 34, INK, 700)

    def rect(self, x, y, w, h, fill, r=0):
        self.shapes.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                           f'fill="{fill}" rx="{r}"/>')

    def text(self, x, y, value, size=20, color=INK, weight=450, center=False):
        anchor = 'middle' if center else 'start'
        self.shapes.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                           f'font-weight="{weight}" text-anchor="{anchor}">'
                           f'{escape(str(value))}</text>')

    def wave(self, xs, y, raw, color):
        levels = [y-21 if int(v) else y+21 for v in raw]
        path = f'M {xs[0]-54} {levels[0]}'
        for i, x in enumerate(xs):
            if i:
                path += f' H {(x+xs[i-1])//2} V {levels[i]}'
        path += f' H {xs[-1]+54}'
        self.shapes.append(f'<path d="{path}" fill="none" stroke="{color}" '
                           'stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/>')
        for x, z, val in zip(xs, levels, raw, strict=True):
            self.shapes.append(f'<circle cx="{x}" cy="{z}" r="7" fill="{color}" '
                               'stroke="white" stroke-width="2"/>')
            self.text(x, z+(30 if int(val) else -13), '高' if int(val) else '低',
                      17, color, 600, True)

    def render(self):
        return '\n'.join(self.shapes+['</g></svg>'])+'\n'


def first():
    trace = []
    result = delay.run('001', '1', (1,), '100', 'bend', log=trace)
    assert result[0] == 5 and trace[2][-1] == 1
    values = [r[2] for r in trace[:6]]
    following = [1]+values[:-1]
    free = list(map(int, '100100'))
    assert following[:4] == free[:4] and free[4] != following[4]
    p = Drawing('两块板一起动，到底带动了哪一块？',
                '梁停一拍，晚一拍的真连板继续跟随，独自运行的板在第 4 拍露出差异。', 696)
    p.text(62, 102, '一块板晚一拍跟着横梁动，另一块独自按高、低、低循环。开始时两块板的动作完全一样。', 21, DIM)
    p.rect(36, 132, 1088, 396, 'white', 15)
    xs = [272+i*153 for i in range(6)]
    p.rect(xs[2]-74, 143, 300, 372, '#fff1d7', 11)
    p.rect(xs[4]-74, 143, 148, 372, '#fce9e3', 11)
    p.text(63, 175, '拍号', 20, DIM, 600)
    for i, x in enumerate(xs):
        p.text(x, 178, i, 26, INK, 650, True)
    for y in (195, 300, 404):
        p.rect(53, y, 1054, 1, '#d7e2e4')
    for name, label, raw, y, shade in [('横梁','先看这一拍',values,248,SEA),
                                       ('随梁的板','晚一拍',following,351,BLUE),
                                       ('背景板','自己转动',free,455,RED)]:
        p.text(63, y, name, 23, shade, 650)
        p.text(63, y+27, label, 17, DIM)
        p.wave(xs, y, raw, shade)
    p.rect(36, 552, 1088, 118, INK, 14)
    for x, a, b in [(60,'第 0 拍 · 断带','连向当前梁高的两条带子断开。'),
                    (425,'第 2 拍 · 停一下','梁刚抬起，弹片让它再高一拍。'),
                    (783,'第 4 拍 · 分开','只有蓝线还跟着上一拍的梁。')]:
        p.text(x, 597, a, 23, 'white', 650)
        p.text(x, 638, b, 19, '#cee8e3')
    return p.render()


def second():
    lead, loop = '0100110', '01'
    recorded = (lead+loop*4)[:12]
    trials = []
    for bits, lag in [('01',0), ('10',3)]:
        log = []
        kept, _ = replay.operate('01','010',0,bits,tape=(lead,loop),log=log)
        assert kept == 1 << lag
        beam = ''.join(str(v[2]) for v in log)
        stream = ('010'+beam)[3-lag:3-lag+12]
        assert stream == recorded
        trials.append(stream)
    p = Drawing('同一条动作带，能冒充两种传动时差',
                '背景带固定不变。松动次序 01 时它等于本拍横梁，10 时等于三拍前的横梁。', 610)
    p.text(62, 102, '色块里的 0 是低，1 是高。左侧的松动 01 表示先不停、再停一拍，10 则顺序相反。', 21, DIM)
    p.rect(36, 135, 1088, 354, 'white', 14)
    xs = [314+67*i for i in range(12)]
    p.text(61, 177, '背景板的拍号', 19, DIM, 600)
    for t, x in enumerate(xs):
        p.text(x, 177, t, 18, DIM, 600, True)
    for title, sub, row, baseline, shade, lag in [
        ('固定背景板','先写好的动作',recorded,232,INK,None),
        ('松动 01','与本拍横梁一致',trials[0],326,SEA,0),
        ('松动 10','与三拍前横梁一致',trials[1],426,BLUE,3)]:
        p.text(61, baseline-4, title, 23, shade, 700)
        p.text(61, baseline+25, sub, 18, DIM)
        for t, (x, value) in enumerate(zip(xs, row, strict=True)):
            pre = lag is not None and t < lag
            color = '#8e5410' if pre else shade
            p.rect(x-27, baseline-31, 54, 47, color, 7)
            p.text(x, baseline+1, value, 25, 'white', 650, True)
            if lag is not None:
                p.text(x, baseline+41, str(t-lag).replace('-', '−'), 18, color, 600, True)
    p.text(58, 525, '下两行色块下面是所对应的横梁拍号。棕色三格是开局前已给定的历史。', 19, DIM)
    p.text(58, 572, '00 和 11 都会让背景板脱开。四种次序等可能，整局误留概率为 1/2。', 24, INK, 650)
    return p.render()


def figures():
    return {'motion.svg': first(), 'overlap.svg': second()}


if __name__ == '__main__':
    for name, text in figures().items():
        Path(name).write_bytes(text.encode('utf-8'))
