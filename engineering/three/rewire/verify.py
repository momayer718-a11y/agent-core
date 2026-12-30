from pathlib import Path
from hashlib import sha256
from experiment import run, line, pairs

root = Path(__file__).resolve().parent
assert sha256((root/'PLAN.md').read_bytes()).hexdigest() == '4985c0c1807b6a7453c332a76cfd3315e2711fdc3c44d64eadd467c0f15ab31b'
rows = []
for edges in (line, pairs):
    result = run(edges)
    print(result, flush=True)
    rows.append(result)
a,b,_ = rows[0]
c,d,_ = rows[1]
assert 100*b[1][0] >= 2*a['due']
assert 10*sum(b[1][:2]) >= a['due']
assert 10*a['safe_errors'] <= 9*a['old_errors']
assert sum(d[1][:2])*a['due'] < sum(b[1][:2])*c['due']
assert c['end_alarm'] and not c['end_exact']
assert repr(rows) == (root/'expected.txt').read_text().strip()
report = (root/'REPORT.md').read_text()
for counts, timing, examples in rows:
    for row in timing:
        assert '|' + '|'.join(map(str,row)) + '|' in report
    for key in ('changed','end_alarm','end_exact','due_wrong_chart','due_wrong_new'):
        assert str(counts[key]) in report
    assert '|' + str(counts['worlds']) + '|' + '|'.join(
        str(counts[n+'_errors'])+' / '+str(counts[n+'_cases'])
        for n in ('old','safe','best')) + '|' in report
print('Report checked')
print('PASS')
