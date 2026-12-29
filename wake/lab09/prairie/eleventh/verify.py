"""Standalone read-only regeneration and cross-checking using the standard library."""
import sys
sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit('Use python3.14 -B verify.py without optimization.')

from collections import Counter
from pathlib import Path
import csv
import hashlib
import io
import re
from xml.etree import ElementTree

BASE = Path(__file__).resolve().parent
MANIFEST = 'SHA256SUMS.txt'


def integrity():
    files = set()
    for line in (BASE/MANIFEST).read_text(encoding='utf-8').splitlines():
        digest,sep,name = line.partition('  ')
        assert sep and re.fullmatch(r'[0-9a-f]{64}',digest)
        assert re.fullmatch(r'[A-Za-z0-9_-]+\.[A-Za-z0-9]+',name)
        assert name not in files and name!=MANIFEST
        file = BASE/name
        assert file.is_file() and not file.is_symlink(),name
        assert hashlib.sha256(file.read_bytes()).hexdigest()==digest,name
        files.add(name)
    assert len(files)==41 and 'verify.py' in files
    return files


def links(files):
    count = 0
    for name in files:
        if name.endswith('.md'):
            source = (BASE/name).read_text(encoding='utf-8')
            for target in re.findall(r'\]\(([^)]+)\)',source):
                assert target in files or target==MANIFEST,(name,target)
                count += 1
    return count


def match(tables,*files):
    for data,file in zip(tables,files,strict=True):
        stream = io.StringIO(newline='')
        csv.writer(stream,lineterminator='\n').writerows(data)
        assert stream.getvalue().encode('utf-8')==(BASE/file).read_bytes(),file
        print('Rebuilt',file,len(data)-1,flush=True)


def path_check(rows):
    # Treat a path as a walk on links between marked locations.
    # Compare all link counts, post visit counts and marked positions per command.
    for k in ('4','5'):
        sample = [r for r in rows('trace') if r['K']==k]
        position = [0,0]
        trace = [0,0]
        word = sample[0]['initial']
        tags = [0,1,0]
        for i,row in enumerate(sample,1):
            assert int(row['index'])==i
            assert position[0]==position[1]==int(row['at'])
            activity = [] if row['physical_fires']=='-' else list(map(int,row['physical_fires'].split()))
            for x in activity:
                w = list(word)
                assert (w[x-1],w[x])==('0','1')
                w[x-1],w[x] = '1','0'
                word = ''.join(w)
            assert word==row['edges']
            assert [p for p in activity if not p%3]==([position[0]*3] if int(row['yes']) else [])
            traversals = []
            for j,label in enumerate(('base','turn')):
                counts = [0]*3
                visits = [0]*3
                for symbol in row[label+'_hops']:
                    dx = 1 if symbol=='+' else -1
                    counts[(position[j]-(dx==-1))%3] += 1
                    trace[j] += dx
                    position[j] = trace[j]%3
                    visits[position[j]] += 1
                traversals.append((counts,visits))
                assert position[j]==int(row['land'])
                assert trace[j]==int(row[label+'_position'])
            assert traversals[0]==traversals[1]
            tags = [(x+c)%2 for x,c in zip(tags,traversals[0][0])]
            assert ''.join(map(str,tags))==row['tags']
        assert trace==([-1,5] if k=='4' else [1,1])
        assert sum(len(row['base_hops']) for row in sample)==(19 if k=='4' else 33)


def counts(rows):
    def sums(name,fields):
        values = rows(name)
        return tuple(sum(int(r[f]) for r in values) for f in fields.split())
    assert sums('catalogues','cases cut')==(2226,0)
    assert sums('boundary','layouts all_catalogues_different cases same_catalogue common_forever finite cut')==(
        1020,858,29692,1042,22269,7423,0)
    assert sums('live_counts','cases forever rescued faster equal_finite cut')==(4093,2894,176,198,825,0)
    assert sums('equality','cases unique_after intended_active other_active')==(2304,2304,1152,1152)
    assert sums('motion','states stuck')==(869568,0)
    assert max(int(q['max_transient_hops']) for q in rows('motion'))==150
    assert max(int(q['max_commands'])-12*int(q['d'])-12 for q in rows('motion'))<=0
    assert Counter((r['base_net'],r['turn_net']) for r in rows('physical'))=={
        ('-1','5'):16641,('1','1'):16641}
    assert all(r['distinct_after_two']==r['cycles']==r['recurrent_words']=='1' for r in rows('returns'))
    print('Headline numbers and matched path records verified.')


def main():
    files = integrity()
    print('Checksums:',len(files),'relative links:',links(files),flush=True)
    import ring,arcs,live,refusal,minimax,motion,physical,figures
    import check_words,check_live,check_refusal,check_motion
    match(ring.tables(),'words.csv','catalogues.csv')
    match(arcs.tables(),'arcs.csv','boundary.csv')
    check_words.audit()
    match(live.tables(),'live.csv','live_counts.csv','policy.csv')
    check_live.audit()
    match(refusal.tables(),'refusal.csv')
    match(minimax.tables(),'minimax.csv')
    check_refusal.audit()
    match(motion.tables(),'equality.csv','motion.csv')
    match(physical.tables(),'physical.csv','returns.csv','trace.csv')
    check_motion.audit()
    path_check(check_words.rows)
    counts(check_words.rows)
    arts = figures.outputs()
    assert set(arts)=={f for f in files if f.endswith('.svg')}
    for name,svg in arts.items():
        assert svg.encode('utf-8')==(BASE/name).read_bytes()
        assert ElementTree.fromstring(svg).tag.endswith('}svg')
    assert integrity()==files
    print('Rebuilt and parsed',len(arts),'figures.')
    print('PASS')


if __name__=='__main__':
    main()
