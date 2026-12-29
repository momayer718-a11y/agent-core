"""Audit the eight published snapshots in a full clone. Never execute branch code."""
from collections import Counter
import csv
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
FOLDERS = dict(zip("07 08 09 10 11 E1 E2 E3".split(),
                   "lab07 lab08 lab09 lab10 lab11 application shadow transfer".split(),
                   strict=True))
URL = "https://github.com/momayer718-a11y/agent-core/"


def git(*args):
    return subprocess.check_output(["git", "-C", str(HERE), *args])


def lines(*args):
    return git(*args).decode().splitlines()


def require(condition, *where):
    if not condition:
        raise ValueError("Mismatch: " + " ".join(map(str, where)))


COUNTS = (52, 308)


def check():
    manifest = json.loads((HERE / "branches.json").read_text())
    index = (HERE / "INDEX.md").read_text()
    results = (HERE / "RESULTS.md").read_text()
    require(manifest.keys() == FOLDERS.keys(), "branches")
    commits_seen = files_seen = links_seen = 0
    for key, record in manifest.items():
        path = "wake/" + FOLDERS[key] + "/prairie/ninth"
        require(path == record["dir"], key, "path")
        parent, head = record["base"], record["head"]
        history = record["commits"]
        require(all(re.fullmatch("[0-9a-f]{40}", h) for h in [parent, head, *history]),
                key, "object names")
        require(len(history) >= 3 and history[-1] == head, key, "endpoint")
        require(history == lines("rev-list", "--reverse", parent + ".." + head), key, "history")
        require(not lines("ls-tree", "-r", "--full-tree", parent, "--", path), key, "base")
        for i, change in enumerate(history):
            require(lines("show", "-s", "--format=%P", change) == [parent], key, change, "parent")
            names = lines("diff", "--no-renames", "--name-only", parent, change)
            require(names and all(name.startswith(path + "/") for name in names), key, change, "scope")
            docs = [n for n in names if n.endswith(".md")]
            if i < 2 or change == head:
                name = ("PLAN.md", "PIVOT.md")[i] if i < 2 else "REPORT.md"
                require(path + "/" + name in docs, key, change, name)
            if change != head:
                if not docs:
                    require(URL + "commit/" + change in index, key, "commit link")
                for name in docs:
                    require(URL + "blob/" + change + "/" + name in index, key, "link", name)
                    require(git("show", change + ":" + name) == git("show", head + ":" + name),
                            key, change, "document changed", name)
            parent = change
        require(URL + "blob/" + head + "/" + path + "/REPORT.md" in results, key, "report link")
        files = lines("ls-tree", "--full-tree", "-r", "--name-only", head + ":" + path)
        require(set(files) == set(record["files"]) and "verify.py" in files, key, "file inventory")
        links, lengths = [], {}
        for name in files:
            data = git("show", head + ":" + path + "/" + name)
            require(hashlib.sha256(data).hexdigest() == record["files"][name], key, name)
            lengths[name] = data.count(b"\n") + int(bool(data) and not data.endswith(b"\n"))
            if name.endswith(".md"):
                links.extend(re.findall(r"\]\(([^)\n]+)\)", data.decode()))
        for link in links:
            target, mark, anchor = link.partition("#")
            require(target in lengths, key, link)
            if mark:
                require(re.fullmatch(r"L[1-9][0-9]*", anchor)
                        and int(anchor[1:]) <= lengths[target], key, link)
        links_seen += len(links)
        files_seen += len(files)
        commits_seen += len(history)
        print(key, head[:12], len(history), "commits,", len(files), "files")
    require((commits_seen, files_seen) == COUNTS, "totals")
    print(len(manifest), "branches,", commits_seen, "commits,", files_seen, "files verified")
    print(links_seen, "references within branch documents verified")
    figures(manifest)
    center()


def figures(manifest):
    """Cross-check the figures in the summary directly against the pinned tables."""
    def doc(k, name):
        r = manifest[k]
        return git("show", r["head"] + ":" + r["dir"] + "/" + name).decode()

    def rows(k, name):
        delim = "\t" if name.endswith(".tsv") else ","
        return list(csv.DictReader(doc(k, name).splitlines(), delimiter=delim))

    def obj(k, name):
        return json.loads(doc(k, name + ".json"))

    for name, totals in [
            ('rings.tsv', (982800,2316777,16873,8191,983,7699,1765,28)),
            ('chains.tsv', (4717440,18796523,113910,63367,10043,40500,8433,40))]:
        cases = rows('07',name)
        cols = ('bases','missed','loss','gone','flicker','hard','rewet_no_x','strong')
        require(tuple(sum(int(v[k]) for v in cases) for k in cols)==totals,'07',name)
        require(all(int(v['loss'])==int(v['gone'])+int(v['flicker'])+int(v['hard'])
                    for v in cases), '07 partition', name)
    reach = [v for i in range(6) for v in rows('07',f'space_chain{i}.tsv')]
    require(len(reach)==113910 and sum(int(v['joint']) for v in reach)==0, '07 chain')
    del reach
    wind = rows('07','wind.tsv')
    fields = ('bases','missed','held','delayed','loss','gone','flicker','hard',
              'joint','main','both','normal_both')
    require(tuple(sum(int(r[k]) for r in wind) for k in fields) ==
            (8626176,17735395,16806385,670067,258943,153272,57116,48555,718,24,20,8),
            '07 unequal wear')
    require(all(int(r['held'])+int(r['delayed'])+int(r['loss'])==int(r['missed'])
                and int(r['gone'])+int(r['flicker'])+int(r['hard'])==int(r['loss'])
                for r in wind), '07 wind partition')
    returns = rows('07','returns.tsv')
    require(len({(v['table'],v['row']) for v in returns}) == len(returns) == 24
            and len({tuple(v[k] for k in ('H','q','chain','slow','j','l','t'))
                     for v in returns})==22, '07 separate cases')
    require(sum(v['side_used']=='0' and v['through']=='0' and v['spill']!='-'
                for v in returns)==13, '07 spill before first use')
    require(Counter((v['new_late'],v['new_count']) for v in returns)==
            {('0','1'):19, ('1','4'):5}, '07 temporary and lasting routes')
    require(len({tuple(v[k] for k in ('H','q','chain','slow','j','l','t'))
                 for v in returns if v['new_late']=='1'})==3, '07 lasting settings')
    flat_failures = 0
    for sheet in sorted({v['table'] for v in returns}):
        table = doc('07',sheet).splitlines()
        for v in returns:
            if v['table'] != sheet:
                continue
            r = dict(zip(table[0].split('\t'),table[int(v['row'])].split('\t'),strict=True))
            path, loop = v['new_path'], r['beta'].split('|')[1]
            require(r['main']==r['wear']=='1' and r['menu']=='I' and r['beta']==v['actual']
                    and r['fixed']=='R' and r['strong']==v['strong']
                    and path not in r['old'] and r['old_at']=='0' and r['stable']!='0'
                    and r['beta'][int(v['first_new'])-1]==path
                    and r['beta'].count(path)==int(v['new_count'])
                    and sorted(r['feasible'])==sorted(r['shifted'])==list('FFN')
                    and r['same']=='000', '07 stock at a different site', sheet, v['row'])
            flat_failures += r['flat_at']=='0'
            if v['new_late']=='1':
                require(len(loop)==22 and loop.count(path)==3 and r['xever']=='0',
                        '07 new route without crosspipe')
    require(flat_failures==20, '07 flat costs')
    dose = next(r for r in rows('07','dose.tsv') if r['lower']=='4' and r['higher']=='5')
    require([int(dose[k]) for k in ('pairs','RN','RF','FR','lose_main','hold_main')]==
            [14865,14,18,101,1,6], '07 matched doses')

    c = rows('08','census.csv')
    require([sum(int(r[k]) for r in c) for k in ('total','gap','relapse','restored','strict')]
            == [8122506,6927936,841432,1209774,198776], '08 salt')
    h = {r['h']:r for r in rows('08','sight.csv') if r['m']=='4'}
    require(h['2']['restored']==h['2']['also_punctual']=='5952' and h['2']['strict']=='0'
            and h['3']['strict']=='7104' and h['5']['strict']=='8256', '08 horizon')
    rates = rows('08','bounds.csv')
    require([int(r['event_weight']) for r in rates]==[0,8256,20832] and
            all(int(r['words'])==14**8 for r in rates),'08 eight draws')
    require(all(int(r['nonzero_residuals'])==0 for r in rows('08','margins.csv')),
            '08 seven draw marginals')
    certificate=rows('08','certificate.csv')
    for r in rows('08','range.csv'):
        selected=[v for v in certificate if (r['symmetry'],r['goal'])==(v['symmetry'],v['goal'])]
        require(len(selected)==int(r['classes']) and
                sum(Fraction(v['weight'])*int(v['event_words']) for v in selected)
                == Fraction(r['event_weight']) == 8256*Fraction(r['vs_iid']), '08 symmetry')

    census = next(r for r in rows('09','census.csv') if r['n']=='5')
    require([int(census[a]) for a in ('labelled','legal','winners','winning_orbits')]
            == [24300000,4740672,48,2], '09 majority')
    eq = rows('09','exact.csv')
    require([(r['feedback'],r['lower'],r['upper']) for r in eq if r['n']=='5'] ==
            [('0','7','7'),('1','6','6')], '09 query costs')
    fixed = {(r['j0'],r['j1']):r['minimum'] for r in rows('09','returns.csv') if r['n']=='13'}
    require(fixed['6','5']=='11' and fixed['6','9']=='inf', '09 recirculation')

    choices = rows('10','repair.csv')
    demand = [r for r in choices if r['strict']=='1']
    require(len(rows('10','brakes.csv'))==680 and len(choices)==500, '10 opportunities')
    require(Counter(r['cast'] for r in choices)=={'0':20,'3':240,'7':30,'5':210},
            '10 survivors')
    require(len(demand)==70 and all(r['cast']=='5' and int(r['no_Y'])>0
            and int(r['reset'])>0 for r in demand),'10 single intervention')
    require(sum(int(r['late_Y'])>0 for r in demand)==20 and
            sum(r['same_gap_set']=='0' for r in demand)==59,'10 continued need')

    # Re-implement rule 2213 for all initial words and both histories.
    def bead(start, entry):
        bits = list(start)
        pos, step = (0, 1) if entry == 'A' else (5, -1)
        seen = set()
        while 0 <= pos < 6:
            state = tuple(bits), pos, step
            require(state not in seen, '11 internal cycle')
            seen.add(state)
            if bits[pos] == '0':
                bits[pos], step = '1', 1
            else:
                bits[pos], step = ('0' if step == 1 else '1'), -1
            pos += step
        return ''.join(bits), ('A' if pos < 0 else 'B')

    trace = [line.split() for line in doc('11','mechanisms.txt').splitlines()
             if line.startswith('trace ')]
    require(len(trace) == 2, '11 traces')
    for x, target, period, count in zip(trace, ['101101','111011'], [16,14], [{5,6},{4}]):
        states = {format(n,'06b') for n in range(64)}
        for _ in range(15):
            for entry in x[1]:
                states = {bead(s,entry)[0] for s in states}
        require(states == {target}, '11 write')
        s, word = target, ''
        for entry in 'BA'*(period//2):
            s, exit_side = bead(s,entry)
            word += exit_side
        require(s == target and word == x[-3], '11 cycle')
        require({(word*4)[i:i+28].count('B') for i in range(period)} == count, '11 read window')

    # The 20-input bound uses the formula. The small cases are enumerated.
    asks = [json.loads(t) for t in doc('E1','ask.jsonl').splitlines()]
    games = [r for r in asks if r['mode'] == 'games']
    require([(r['n'],r['fixed'],r['optimal'],r['adversarial']) for r in games]
            == [(2,4,4,4),(3,6,5,7),(4,8,7,10)], 'E1 small optima')
    outside = [r for r in asks if r['mode'] == 'outside']
    require([r['tables'] for r in outside] == [4,226,65472] and
            all(r['outcome'] == {'wrong':r['tables']} for r in outside), 'E1 outside')
    require(outside[0]['first']['wrong'] == ['0110',['11','01','10'],'00'], 'E1 witness')
    require(any(r.get('n') == 20 and r.get('mode') == 'arrival' and
                r.get('asked') == 56 for r in asks), 'E1 failed schedule')

    rules = rows('E2','extension.csv')
    require(Counter(r['case'] for r in rules)=={'aligned':168,'opposed':104,'oneway':16},
            'E2 proof classes')
    sizes = rows('E2','sizes.csv')
    fair = rows('E2','fair.csv')
    require(len({r['rule'] for r in rules})==288 and
            Counter(r['n'] for r in sizes if r['unreachable']=='0')==
            {'5':288,'7':288,'9':288,'11':288}, 'E2 lengths')
    require(len(fair)==576 and all(r['zero_can_avoid']=='1' for r in fair), 'E2 schedule')

    # E3 counts endpoint combinations rather than separate graphs.
    service = rows('E3','service.csv')
    routes = rows('E3','routes.csv')
    tests = rows('E3','trials.csv')
    failed = {int(v['case']): v for v in tests if v['mode'] == 'off'}
    chosen = [int(r['case']) for r in service if r['qualified']=='1']
    require(len(service)==len(routes)==6195 and len(tests)==40788, 'E3 counts')
    require(sum(r['miss']=='3' for r in service)==5331, 'E3 continuous')
    require(len(chosen)==647 and len({routes[j]['id'] for j in chosen})==46, 'E3 strict')
    require(all(failed[j]['first']=='3' and failed[j]['all']=='0' for j in chosen), 'E3 removal')
    require(sum(service[j]['cut']=='2' for j in chosen)==34, 'E3 cut')
    example = routes[3303]
    require((example['old'],example['new'],example['P'])==('23A','289A','5'), 'E3 routes')
    first = {r['mode']:r['all'] for r in tests if r['case']=='3303'}
    require(first['miss']==first['clear']==first['keep6']=='3' and
            first['keep0']==first['off']=='0', 'E3 cold points')

    print("Branch-specific evidence verified.")


def center():
    def table(name):
        with (HERE / (name+".csv")).open() as fp:
            return list(csv.DictReader(fp))
    for data, deposits, expected in [
            ('fresh','marks',(922,736,400,81,36,29,5,168,14,2)),
            ('test','pulse',(3888,3054,1666,349,151,105,10,737,39,0))]:
        trials = [v for v in table(data) if v['mode']=='paint' and v['life']=='28']
        recovered = [v for v in trials if int(v['dry'])>=0 and v['result']=='R']
        require(all(r['same']=='1' for r in recovered),data,'old cycle')
        strict = [v for v in recovered if v['strict']=='1']
        marks = [m for m in table(deposits) if m['life']=='28']
        counts = (len(trials),sum(int(v['dry'])>=0 for v in trials),len(recovered),
                  sum(int(r['firstnew'])>=0 for r in recovered),len(strict),
                  len({r['seed'] for r in strict}),sum(r['erased']==r['calendar']=='N' for r in strict),
                  len(marks),sum(m['normaluses']=='0' for m in marks),sum(int(m['dormant']) for m in marks))
        require(counts==expected,data,'screening totals')
    cases = table('trace')
    v = {(r['case'],int(r['t'])):r for r in cases if r['ring']=='87'}
    require((v['fault',9]['to'],v['both',9]['to'],v['fault',9]['q5'])==('8','32','8'),'old mark')
    require(v['fault',16]['cell']==v['fault',40]['cell']=='3' and
            v['fault',16]['facing']==v['fault',40]['facing']=='1' and
            v['fault',16]['flipped']=='0' and v['fault',40]['flipped']=='1','new mark')
    require(v['fault',4]['target_after']=='0' and v['fault',32]['target_after']=='28' and
            v['fault',41]['scan']==v['fault',41]['flipped']=='1','return')
    switches=table('switch')
    for field,expect in [('functional',78),('exact',61)]:
        require(len({(r['life'],r['ring']) for r in switches
                     if r['kind']=='all' and r[field]=='1'})==expect,'static',field)
    for ring in ['87','115']:
        require([int(r['cut']) for r in table('gap') if r['ring']==ring and r['firstchange']=='-1'
                 and r['result']=='R' and r['permanent']=='32']==list(range(9,20)),'gap',ring)
        require(Counter((r['result'],r['firstchange']=='-1') for r in table('curve')
                        if r['ring']==ring)=={('N',False):1881,('R',False):792,('R',True):576},
                'lifetimes',ring)
    print("Central example, alternate explanations and negative replication verified.")


if __name__ == '__main__':
    check()
