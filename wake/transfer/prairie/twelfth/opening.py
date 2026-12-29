"""First experiment. One release, four base conditions, all assemblies."""
from collections import Counter,defaultdict
from plates import Frame,FRAMES,AT,ALL,V,code,csv

FILES = ('assemblies','history','families','progress','traffic','uses','first')
SCORE = ('one_ok','one_miss','one_extra','one_wrong','two_ok','two_miss','two_extra',
         'two_wrong','reach_ok','reach_miss','reach_extra')
KEYS = ('runs','locks','excluded','unknown','wrong_on','wrong_off','empty',
        'lost_truth','decided','wired','unique','global_facts','local_gap','same_locks',
        'same_banks','idle_locked','idle_excluded','all_strained','ambiguous_strained')


def partition(frame,root):
    # A post hoc observer sees the complete history of the nine relative positions.
    groups = {t:defaultdict(list) for t in AT}
    for w in range(512):
        path = frame.chain(w,root)
        sig = []
        for t,x in enumerate(path):
            sig.append(tuple(x[i]-x[j] for i,j,b in frame.joints))
            if t in groups:
                groups[t][tuple(sig)].append(w)
    labels = {}
    for t,db in groups.items():
        for values in db.values():
            lo,hi = ALL,0
            for w in values:
                lo &= w
                hi |= w
            rec = (min(values),len(values),lo,ALL^hi)
            for w in values:
                labels[t,w] = rec
    return labels


def collect():
    head = ('frame','wiring','start','connected')
    runs = [(*head,'truth','strained','shock_onset','quiet_onset','locked','excluded','waiting',
             'sizes','equiv','class_size','always_on','always_off','first_decided','first_wired',
             'wrong_on','wrong_off','empty','lost_truth','drive_changes','idle_locked','idle_excluded')]
    history = [('frame','wiring','start','t','locked','excluded','sizes','family','n','always_on','always_off')]
    families = [('frame','start','family','members','always_on','always_off','n')]
    progress = [('frame','connected','t',*KEYS)]
    traffic = [('frame','truth','installed',*SCORE)]
    uses = [('frame','connected','method','runs','perfect_two','perfect_reach',*SCORE)]
    samples = [('kind','frame','wiring','start','alternative','receiver','source1','source2','observed')]
    examples = {}
    for name in FRAMES:
        frame = Frame(name)
        totals = defaultdict(Counter)
        used = defaultdict(Counter)
        pairs = set()
        rows,seqs = [],[]
        for root in V:
            labels = partition(frame,root)
            family = defaultdict(list)
            for w in range(512):
                main = frame.chain(w,root,base=1)
                quiet = frame.chain(w,root)
                cases = tuple(frame.follow(main))
                clean = tuple(frame.follow(quiet))
                idle = [tuple(frame.follow(frame.chain(w,None,base=b))) for b in (0,1)]
                connected = int(frame.reach(w)[0]==63)
                truth = frame.intervene(w,main[1])
                assert truth==w
                info = (name,code(w),root,connected)
                fast = frame.first_motion(main)
                calm = frame.first_motion(quiet)
                first = wired = -1
                empty = loss = changes = idle_on = idle_off = 0
                for t,banks in enumerate(cases):
                    on,off = frame.marks(banks)
                    unknown = ALL^(on|off)
                    false_on = (on&~truth).bit_count()
                    false_off = (off&truth).bit_count()
                    decided = on==truth and off==(ALL^truth)
                    if decided and first<0:
                        first = t
                    if on==truth and wired<0:
                        wired = t
                    changed = banks!=clean[t]
                    empty |= int(any(not c for c in banks))
                    loss |= int(not frame.truth_survives(w,banks))
                    changes += int(changed)
                    idle_on |= int(any(frame.marks(z[t])[0] for z in idle))
                    idle_off |= int(any(frame.marks(z[t])[1] for z in idle))
                    if t not in AT:
                        continue
                    strained = frame.stretched(main[:t+1])
                    a,n,pos,neg = labels[t,w]
                    sizes = ''.join(str(len(c)) for c in banks)
                    seqs.append((name,code(w),root,t,code(on),code(off),sizes,code(a),n,code(pos),code(neg)))
                    all_used = (strained&truth)==truth
                    facts = (pos|neg).bit_count()
                    vals = (1,on.bit_count(),off.bit_count(),unknown.bit_count(),false_on,false_off,empty,loss,
                            decided,on==truth,n==1,facts,((pos|neg)&unknown).bit_count(),
                            (on,off)==frame.marks(clean[t]),not changed,idle_on,idle_off,all_used,all_used and n>1)
                    totals[connected,t].update(dict(zip(KEYS,vals,strict=True)))
                family[a].append(w)
                assert labels[6,w]==labels[24,w]
                rows.append((*info,code(truth),code(strained),code(fast),code(calm),code(on),code(off),
                            code(unknown),sizes,code(a),n,code(pos),code(neg),first,wired,
                            false_on,false_off,empty,loss,changes,idle_on,idle_off))
                modes = (('locked',on),('onset_drive',fast),('onset_quiet',calm),('all',ALL),('none',0),
                         ('omniscient_intersection',pos))
                for method,net in modes:
                    scores = frame.score(truth,net)
                    pairs.add((truth,net))
                    cnt = used[connected,method]
                    cnt.update(dict(zip(SCORE,scores,strict=True)))
                    cnt['runs'] += 1
                    cnt['perfect_two'] += scores[4]==60
                    cnt['perfect_reach'] += scores[8]==30
                if connected:
                    def record(kind,alt='-',j='-',u='-',v='-',got='-'):
                        item = (name,code(w),root,alt,j,u,v,got)
                        if kind not in examples or item<examples[kind]:
                            examples[kind] = item
                    if n>1 and all_used:
                        other = next(g for g in range(512) if g!=w and labels[24,g][0]==a)
                        record('strained_twin',code(other))
                    if n==1 and not decided:
                        record('local_only')
                    if on!=truth and frame.score(truth,on)[8]==30:
                        record('reach_hides_loss')
                    if on&~truth==0 and frame.score(truth,on)[6]:
                        for j in V:
                            for u in V:
                                for v in range(u+1,6):
                                    if j in (u,v):
                                        continue
                                    got = frame.pulses(on,j,(u,v))
                                    if got!=-1 and frame.pulses(truth,j,(u,v))==-1:
                                        record('collision','-',j,u,v,got)
            for a,values in sorted(family.items()):
                _,n,pos,neg = labels[24,a]
                families.append((name,root,code(a),' '.join(map(code,values)),code(pos),code(neg),n))
        runs.extend(sorted(rows))
        history.extend(sorted(seqs))
        for (connected,t),cnt in sorted(totals.items()):
            progress.append((name,connected,t,*(cnt[k] for k in KEYS)))
        for truth,net in sorted(pairs):
            traffic.append((name,code(truth),code(net),*frame.score(truth,net)))
        for (conn,method),cnt in sorted(used.items()):
            uses.append((name,conn,method,cnt['runs'],cnt['perfect_two'],cnt['perfect_reach'],
                         *(cnt[k] for k in SCORE)))
    samples.extend((kind,*item) for kind,item in sorted(examples.items()))
    return tuple(map(csv,(runs,history,families,progress,traffic,uses,samples)))


if __name__=='__main__':
    from pathlib import Path
    for name,data in zip(FILES,collect(),strict=True):
        print(name,data.count('\n')-1,len(data))
        assert len(data)<4000000
        Path(name+'.csv').write_text(data)
