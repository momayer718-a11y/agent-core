"""Plot three nominal trajectories as piecewise quadratic Bezier curves."""
from contextlib import redirect_stdout
from fractions import Fraction as Q
from io import StringIO
from pathlib import Path
from motion import S, F, stroke
from areas import single, pair


def trace(fs, i):
    log = StringIO()
    d = Q('.64')
    with redirect_stdout(log):
        path = stroke.__wrapped__(d, fs, trace=True)[i]
    x = Q(0)
    segments = []
    for line in log.getvalue().splitlines():
        t, dt, _, *data = map(Q, line.split())
        w = data[len(fs)+i]
        a = data[2*len(fs):]
        mid = x+w*dt/2
        ramp = 4 if t < Q(1, 4) else (-4 if d <= t < d+Q(1, 4) else 0)
        end = 2*mid-x+(a[i]+sum(a)-ramp)*dt**2/2
        segments.append((t, x, t+dt/2, mid, t+dt, end))
        x = end
    assert x == path.end
    shift = segments[-1][-2]
    assert shift == Q('6.89')
    both = segments + [(t+shift, x-y, m+shift, x-z, e+shift, x-b)
                       for t, y, m, z, e, b in segments]
    peak = max((y, t) for t, y, *_ in both)
    assert peak[0] == (pair(d, S, F) if len(fs) == 2 else single(d, F))[i][1]
    return both, peak


def render():
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1140" height="460" viewBox="0 0 1140 460">',
           '<title>标称双行程样机的相对位置与越线细节</title>',
           '<rect width="1140" height="460" fill="#fafbf9"/>',
           '<g font-family="sans-serif" fill="#192e37">']
    add = out.append

    def label(x, y, text, color='#192e37', size=15, align='start'):
        add(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{color}" text-anchor="{align}">{text}</text>')

    def line(x1, y1, x2, y2, color, style=''):
        add(f'<path d="M{x1:.2f} {y1:.2f} L{x2:.2f} {y2:.2f}" stroke="{color}" {style}/>')

    curves = [(trace((S, F), 0), '#889398', '混放的慢件'),
              (trace((F,), 0), '#3459ac', '单放的快件'),
              (trace((S, F), 1), '#00816e', '混放的快件')]
    label(35, 39, '同一块快件，混放才越线', size=24)
    for index, (_, color, text) in enumerate(curves):
        left = 530+index*155
        line(left, 32, left+32, 32, color, 'stroke-width="3"')
        label(left+41, 37, text, color)
    label(1035, 37, '报警线', '#ad4a21')
    line(995, 32, 1025, 32, '#ad4a21', 'stroke-dasharray="6 4" stroke-width="2"')

    def panel(tag, left, right, t0, t1, y0, y1, times, levels, title):
        def tx(t):
            return left+(float(t)-t0)/(t1-t0)*(right-left)

        def ty(y):
            return 385-(float(y)-y0)/(y1-y0)*280

        label(left, 83, title, size=18)
        add(f'<clipPath id="{tag}"><rect x="{left}" y="105" width="{right-left}" height="280"/></clipPath>')
        for v in times:
            line(tx(v), 105, tx(v), 385, '#e3e8e6')
            label(tx(v), 410, str(v), align='middle')
        for v in levels:
            line(left, ty(v), right, ty(v), '#abbcb8' if v == 0 else '#e3e8e6')
            label(left-10, ty(v)+5, str(v), align='end')
        line(left, ty(.206), right, ty(.206), '#ad4a21', 'stroke-dasharray="6 4" stroke-width="2"')
        label(left-10, ty(.206)+5, '0.206', '#ad4a21', align='end')
        add(f'<g clip-path="url(#{tag})">')
        for (parts, (peak, moment)), color, _ in curves:
            commands = ['M' + f'{tx(0):.3f} {ty(0):.3f}']
            for t, y, m, z, e, b in parts:
                commands.append(f'Q{tx(m):.3f} {ty(z):.3f} {tx(e):.3f} {ty(b):.3f}')
            path = ' '.join(commands)
            add(f'<path d="{path}" stroke="{color}" stroke-width="2.8" fill="none"/>')
            if tag == 'detail' and float(peak) > y0:
                add(f'<circle cx="{tx(moment):.3f}" cy="{ty(peak):.3f}" r="4" fill="{color}"/>')
                label(tx(moment), ty(peak)-11, f'{float(peak):.5f}', color, align='middle')
        add('</g>')
        label((left+right)/2, 440, '时间', '#56676e', align='middle')
    panel('whole', 82, 616, 0, 13.78, -.36, .25, [0, 2, 4, 6.89, 9, 11, 13.78],
          [-.3, -.2, -.1, 0, .1], '沿槽位置 · 完整往返')
    panel('detail', 725, 1100, 7.4, 7.7, .178, .222, [7.4, 7.5, 7.6, 7.7],
          [.18, .19, .20, .22], '回程放大 · 右端峰值')
    return '\n'.join(out+['</g>', '</svg>', ''])


if __name__ == '__main__':
    Path('paths.svg').write_text(render())
