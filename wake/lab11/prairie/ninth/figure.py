"""A static figure made only from the two recorded six-cell traces."""
from pathlib import Path


def main():
    rows = [line.split() for line in Path(__file__).with_name('mechanisms.txt').read_text().splitlines()
            if line.startswith('trace ')]
    assert len(rows) == 2
    ink = '#122E42'
    muted = '#496679'
    warm = '#C54A19'
    print('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1160 436" width="1160" height="436">')
    print('<title>同样的探测顺序，两种不同的出口记录</title>')
    print('<desc>六格，主对各重复十五遍。任意连续二十八颗中，第一组右出五或六颗，第二组四颗。</desc>')
    print('<rect width="1160" height="436" rx="18" fill="#F5F8F9"/>')
    print('<g font-family="sans-serif" fill="' + ink + '">')

    def label(x, y, s, size=19, colour=ink, bold=False, center=False):
        weight = 700 if bold else 400
        alignment = 'middle' if center else 'start'
        print(f'<text x="{x}" y="{y}" text-anchor="{alignment}" font-size="{size}" '
              f'font-weight="{weight}" fill="{colour}">{s}</text>')

    def bead(x, y, outward):
        if outward:
            print(f'<rect x="{x-8}" y="{y-8}" width="16" height="16" rx="2" fill="{warm}"/>')
        else:
            print(f'<circle cx="{x}" cy="{y}" r="5" fill="#567A90"/>')

    label(36, 48, '写入顺序不同，读到的出口比例不同', 28, bold=True)
    bead(927, 39, False)
    label(944, 46, '左出', 18, muted)
    bead(1032, 39, True)
    label(1049, 46, '右出', 18, warm)
    label(36, 96, '各重复 15 遍', 17, muted)
    label(211, 96, '写后六格', 17, muted)
    label(414, 96, '从 B 开始，交替送入 B 和 A。图中为最初 28 颗的出口', 17, muted)
    label(1094, 96, '右出', 17, muted, center=True)
    for i in (0, 6, 13, 20, 27):
        x = 422 + i * 22
        label(x, 138, i + 1, 15, muted, center=True)
        print(f'<line x1="{x}" x2="{x}" y1="148" y2="289" stroke="#D8E3E8"/>')
    for i, row in enumerate(rows):
        word, value, cycle = row[1], int(row[-4]), row[-3]
        y = 180 + i * 79
        label(36, y + 8, word, 23, bold=True)
        for j, b in enumerate(format(value, '06b')):
            x = 220 + 26 * j
            fill = ink if b == '1' else '#DFE8EC'
            print(f'<rect x="{x-11}" y="{y-16}" width="22" height="32" rx="4" fill="{fill}"/>')
            label(x, y + 6, b, 17, '#FFFFFF' if b == '1' else ink, True, True)
        sample = (cycle * 2)[:28]
        assert len(sample) == 28
        for j, b in enumerate(sample):
            bead(422 + 22 * j, y, b == 'B')
        label(1094, y + 8, sample.count('B'), 25, warm, True, True)
    print('<line x1="36" x2="1124" y1="310" y2="310" stroke="#CEDDE5"/>')
    label(36, 359, '即使错过开头，任取连续 28 颗也能分辨', 23, bold=True)
    label(36, 399, '第一组右出 5 或 6 颗，第二组恰好 4 颗。观察者只需数出口，无须知道当前轮到哪个入口。', 19, muted)
    print('</g>')
    print('</svg>')


if __name__ == '__main__':
    main()
