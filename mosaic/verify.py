"""Read-only replay of all sealed choices. Requires the separate local run directory."""
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import cut, decoder, drift, fog, host, measure, rename, repeat, retention, tide, tide_stats
from .host import ARMS, ISLANDS, MODELS, SITES, addresses, open_db, require


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


def gate_hashes(root):
    """Accept a single complete source version. Never execute archived scripts."""
    repo=Path(__file__).parent
    expected={}
    for line in (repo/'frozen.sha256').read_text().splitlines():
        digest,name=line.split()
        expected[name]=digest
    slots={'entry-'+g for g in drift.PASSES}
    plans=set(expected)-slots
    folder=root/'private/plans'
    require({p.name for p in folder.iterdir()}==plans,'plan inventory')
    observed={name:checksum(folder/name) for name in plans}
    if observed=={name:expected[name] for name in plans}:
        # The first run predates explicit closing of SQLite connections.
        return {g:expected['entry-'+g] for g in drift.PASSES}
    require(observed=={name:checksum(repo/name) for name in plans},'source snapshots')
    return {g:sha256(content).hexdigest() for g,content in drift.entries().items()}


def check_gate(root,folder,query,values,roster,closed,entry):
    with closing(open_db(folder)) as db:
        rows=db.execute('SELECT lane,model FROM decisions '+query+' ORDER BY rowid',values).fetchall()
    names={k for k,m in rows}
    expected=''.join(f'{m} {k}\n' for k,m in rows)
    require((root/'private/results'/roster).read_text()==expected,roster)
    gates=folder/'private'/closed
    require(names=={x.name for x in gates.iterdir()},(roster,'gates'))
    require(all(checksum(gates/k)==entry for k in names),(roster,'executable'))
    return rows


def inventory(root):
    entries=gate_hashes(root)
    seen=[]
    for f,count in [('',180),('cut',24),('repeat',36),('tide',84),('fog',48),('rename',24)]:
        folder=root/f
        require(not (folder/'gate').exists() or not list((folder/'gate').iterdir()),'active gate')
        with closing(open_db(folder)) as db:
            require(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'integrity')
            require(db.execute('SELECT count(*),count(args),count(result) FROM decisions').fetchone()==(count,)*3,f)
        if f in ('','tide'):
            stages=(0,1,2) if not f else (3,4)
            for g in stages:
                roster=f'roster{g}' if not f else f'tide{g}-roster'
                entry=entries['s' if f else 'p']
                seen.extend(check_gate(root,folder,'WHERE gen=?',(g,),roster,f'closed-{g}',entry))
        else:
            entry=entries['f' if f in ('fog','rename') else 'p']
            seen.extend(check_gate(root,folder,'',(),f+'-roster','closed',entry))
    holdout=root/'drift'
    require(not (holdout/'gate').exists(),'drift active gate')
    with closing(open_db(holdout)) as db:
        rows=db.execute('SELECT lane,model,phase FROM decisions ORDER BY rowid').fetchall()
        require(len(rows)==144,'holdout count')
        for stage,items in enumerate((rows[:48],rows[48:])):
            expected=''.join(f'{m} {k}\n' for k,m,g in items)
            manifest=root/'private/results'/f'drift{stage}-roster'
            require(manifest.read_text()==expected,'drift order')
            directory=holdout/'private'/f'closed-{stage}'
            require({p.name for p in directory.iterdir()}=={k for k,m,g in items},'drift gates')
            require(all(checksum(directory/k)==entries[g] for k,m,g in items),'drift script')
        seen.extend((k,m) for k,m,g in rows)
    models=Counter(m for k,m in seen)
    require(len(seen)==len({k for k,m in seen})==540,'row or ID count')
    require(models==dict(zip(MODELS,(130,150,130,130))),'assignments')
    print('verified',len(seen),'sealed moves, 7 databases, planned model seats',dict(models))


def read_surface(root,clause='',values=()):
    with closing(open_db(root)) as db:
        return {(i,a):json.loads(v) for i,a,v in db.execute(
                'SELECT island,arm,input FROM decisions '+clause,values)}


def layers(root,parents,results):
    # Decode seats directly through their public presentation.
    second=read_surface(root,'WHERE gen=1')
    third=read_surface(root,'WHERE gen=2')
    fourth=read_surface(root/'tide','WHERE gen=3')
    fifth=read_surface(root/'tide','WHERE gen=4')
    fogged=read_surface(root/'fog')
    for i in ISLANDS:
        v1,v2,v3,v4=(addresses(i,g) for g in range(1,5))
        for a in ARMS:
            ash=second[i,a]
            require(set(ash)=={'ash','want'} and {v1[j-1] for j in ash['ash']}==set(parents[i,0,a]),'ash')
            require(set(third[i,a])=={'links'},'labels')
            links=third[i,a]['links']
            s=parents[i,1,a]
            for j,p in enumerate(s):
                require({v2[q-1] for q in links[v2.index(p)]}=={s[j-1],s[(j+1)%16]},'ring')
        panels=[fourth[i,b]['table'] for b in 'ytu']
        require(len({fourth[i,b]['want'] for b in 'ytu'})==1,'goal')
        require(all(y[:2]==t[:2]==u[:2] and u[2]=='·'
                    for y,t,u in zip(*panels,strict=True)),'weather')
        lineages=[set(parents[i,2,a]) for a in 'YT']
        for q in range(2):
            axis={v3[j] for j,row in enumerate(panels[0]) if row[q]==panels[0][0][q]}
            require(any(axis==l or set(SITES)-axis==l for l in lineages),'lineage')
        duplicate=lineages[0]==lineages[1] or lineages[0].isdisjoint(lineages[1])
        require(sum(y!=t for y,t in zip(*panels[:2]))==(0 if duplicate else 2),'probes')
        for a in 'ytur':
            arr=fifth[i,a]['table']
            require(fogged[i,a]==dict(table=[row[1:] for row in arr]),'withheld column')
            holes={v4[j] for j,row in enumerate(arr) if row[1]=='·'}
            expected=set(results[i,3,a]) if a!='r' else tide.coast(i,parents).random_holes
            require(len(holes)==8 and holes==expected,'echo')
    with closing(open_db(root/'rename')) as db:
        for n,a,v in db.execute('SELECT seed,arm,input FROM decisions'):
            order=rename.ids(n,results)
            old=addresses(rename.ORIGIN,4)
            table=fogged[rename.ORIGIN,a]['table']
            remapped=[table[old.index(p)] for p in order]
            require(dict(table=remapped)==json.loads(v),'renumbered inputs')
            require(remapped[:8].count(['·'])==remapped[::2].count(['·'])==4,'balance')
    print('verified ash, full adjacency, donor signals, matched probes, erasure and masked echo')


def verify(root):
    inventory(root)
    parents=host.audit(root)
    cut.read(root/'cut',parents)
    repeat.read(root/'repeat')
    data=tide.read(root/'tide',parents)
    fog.read(root/'fog',parents,data)
    rename.read(root/'rename',parents,data)
    layers(root,parents,data)
    measure.report(parents,3)
    retention.report(parents)
    cut.report(root/'cut',parents)
    repeat.report(root/'repeat')
    tide_stats.report(parents,data)
    fog.report(root/'fog',parents,data)
    rename.report(root/'rename',parents,data)
    decoder.discovered(root)
    holdout=drift.read(root/'drift')
    decoder.report(holdout)
    with closing(open_db(root/'drift')) as db:
        obs={(i,g,a):json.loads(txt) for i,g,a,txt in db.execute(
             'SELECT island,phase,arm,input FROM decisions')}
        for i in drift.ISLES:
            for a in drift.ARMS:
                s=obs[i,'s',a]['table']
                f=obs[i,'f',a]['table']
                require([v[1:] for v in s]==f,'drift mask')
                hidden={drift.ids(i,'f')[j] for j,x in enumerate(f) if x==['·']}
                require(hidden==set(holdout[i,'p',a]),'drift gap')
    print('all sealed inputs and moves replayed')


if __name__=='__main__':
    verify(Path(sys.argv[1]).resolve())
