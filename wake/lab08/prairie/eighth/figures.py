"""Static illustrations of two mechanisms. No sampled trajectories."""
from decimal import Decimal as D, localcontext

from turnover import listings


INK = '#132f42'
MID = '#475e69'
BLUE = '#215da2'
GREEN = '#006e5d'
RED = '#a83c25'


def canvas(height, title):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height}" '
        f'viewBox="0 0 1000 {height}" role="img">',
        f'<title>{title}</title>',
        f'<rect width="1000" height="{height}" fill="#f8faf9"/>',
        '<g font-family="PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif">',
        label(38, 47, title, 26, INK, 'start', 650)
    ]


def label(x, y, word, size=20, color=MID, align='middle', weight=400):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
            f'text-anchor="{align}" font-weight="{weight}">{word}</text>')


def finish(parts):
    return '\n'.join([*parts, '</g>', '</svg>', ''])


def arcs():
    art = canvas(403, '相邻两级的合用范围错开，同一种偏好仍能跨越奇偶')
    art.append(label(38, 85, '横轴为订单偏好，圆周从 0 剪开。色带长度都是 4/9。', 19, MID, 'start'))
    left, width = 232, 700
    match = []
    with localcontext() as ctx:
        ctx.prec = 40
        for k in range(1, 5):
            y = 103+54*k
            x = (k*D(2).sqrt()/3) % 1
            z = x+D(4)/9
            color = BLUE if k % 2 else GREEN
            art.append(label(39, y+7, f'水位 {2*k-1}    第 {k} 级', 21, color, 'start', 600))
            art.append(f'<rect x="{left}" y="{y-15}" width="{width}" height="30" fill="#e1e8ec"/>')
            for lo, hi in [(x, min(z, 1)), (0, max(0, z-1))]:
                if lo < hi:
                    if lo <= D('0.9') < hi:
                        match.append(k)
                    art.append(f'<rect x="{left+width*lo:.3f}" y="{y-15}" '
                               f'width="{width*(hi-lo):.3f}" height="30" fill="{color}"/>')
    assert match == [1, 4]
    for i in range(5):
        art.append(label(left+175*i, 129, ['0', '0.25', '0.50', '0.75', '1'][i], 17))
    marker = left+630
    art.extend([label(marker, 91, '偏好 0.90', 20, RED, 'middle', 600),
                f'<path d="M{marker} 103 V342" stroke="white" stroke-width="5"/>',
                f'<path d="M{marker} 103 V342" stroke="{RED}" stroke-width="3" stroke-dasharray="7 4"/>',
                label(38, 377, '例如偏好为 0.90 的订单在第 1、4 级都合用。每单只来一天，图中对比的是同一偏好的可选水位。',
                      18, INK, 'start')])
    return finish(art)


def row(art, start, gap, y, levels, color):
    for i, x in enumerate(levels):
        pos = start+i*gap
        if i:
            art.append(f'<path d="M{pos-gap+32} {y} H{pos-33}" stroke="{color}" stroke-width="2"/>')
            art.append(f'<path d="M{pos-39} {y-5} l10 5 -10 5 Z" fill="{color}"/>')
        art.append(f'<circle cx="{pos}" cy="{y}" r="24" stroke="{color}" stroke-width="2" fill="white"/>')
        art.append(label(pos, y+8, x, 23, color, 'middle', 650))


def split():
    art = canvas(452, '同一项运输在水位 25 有单、24 缺单，才会露出分岔')
    paths = []
    for gain in (1, 2):
        jobs = listings(6, gain)
        assert jobs[25][0] == jobs[24][0]
        x = 27
        path = [x]
        while x and len(path) < 13:
            _, s = jobs[x]
            x = x+s if s and x != 24 else max(0, x-4)
            path.append(x)
        paths.append(path)
    assert paths[0][:6] == paths[1][:6] == [27, 29, 25, 28, 24, 20]
    assert paths[0][5:9] == [20, 21, 23, 25]
    assert paths[1][5:] == [20, 22, 18, 14, 10, 6, 2, 0]
    row(art, 90, 164, 109, paths[0][:6], INK)
    for i, word in enumerate(('顶层出发', '自然回落', 'C 有单', '自然回落', 'C 缺单', '到达分岔')):
        art.append(label(90+164*i, 164, word, 19, BLUE if i == 2 else RED if i == 4 else MID))
    art += ['<path d="M38 191 H962" stroke="#cad7db" stroke-width="2"/>',
            label(38, 228, '以下从 20 继续，假定之后所有运输都有单。', 20, MID, 'start'),
            label(38, 294, '冲淤后升 1 格', 21, GREEN, 'start', 600),
            label(38, 382, '冲淤后升 2 格', 21, RED, 'start', 600)]
    row(art, 246, 96, 287, paths[0][5:9], GREEN)
    art.append(label(592, 294, '回到上层，再次遇到 C', 20, GREEN, 'start'))
    row(art, 246, 96, 375, paths[1][5:], RED)
    art.append(label(38, 430, '22、18、14、10、6、2 都没有合用的运输，水还在时接替就已经结束。', 18, INK, 'start'))
    return finish(art)


def figures():
    return {'arcs.svg': arcs(), 'split.svg': split()}
