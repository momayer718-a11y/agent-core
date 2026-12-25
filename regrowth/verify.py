"""Read-only end-to-end audit of a concluded run. No live model or service access."""
from pathlib import Path
import re,sys
from . import (checkpoint,consistency,consequence,crosscheck,desktop,environments as e,geometry,
               history,opening,pairs,predict,repetition,signals,flag,family,sensitivity,recovered,permission,clues,activity)
from .environments import check,digest,dump

STUDY='ca8be0cb227bb401dcbdf93d59f33246f107a6f0245a3399e69e889ac9c4f26f'
REFERENCE='b729ca8de1014fa067e77a3c854a4ee1c0fcfbb530aa1dac690c45df1b10984e'
FIRST_STAGE='17a4d67b72bfa5d92a4fdc6eca1bc819e83aa9080412c1b73ee7ad580c10cc63'
LOCKS={'REPETITION.md','PAIRS.md','CODING.md','CONSEQUENCE.md','PREDICTION.md','predict.py',
       'OPENING.md','FLAG.md','FAMILY.md'}


def confirm(root,file):
    lines=file.read_text().splitlines()
    check(lines and not file.is_symlink(),'empty or indirect list')
    paths={}
    for line in lines:
        value,name=line.split('  ',1)
        check(re.fullmatch('[a-f0-9]{64}',value) and name not in paths,'ambiguous entry')
        path=root/name
        check(path.resolve().is_relative_to(root.resolve()) and not path.is_symlink()
              and path.is_file() and digest(path.read_bytes())==value,'mismatch '+name)
        paths[name]=value
    return paths


def documents(root,legacy,final=True):
    check(digest((root/'SEALED').read_bytes())==STUDY,'different preregistration')
    check(digest((legacy/'SHA256SUMS').read_bytes())==REFERENCE,'different reference')
    items=confirm(legacy,legacy/'SHA256SUMS')
    locked={}
    for p in (root/'work').glob('*.sha256'):
        more=confirm(root,p)
        check(not more.keys()&locked.keys(),'duplicate private file')
        locked.update(more)
    required={'work/'+x for x in LOCKS}
    if final:
        required.add('work/forecast.json')
    check(required<=locked.keys(),'missing analysis protocol')
    for k in LOCKS:
        check((root/'work'/k).read_bytes()==(Path(__file__).parent/k).read_bytes(),'analysis changed '+k)
    return dict(previous=len(items),sealed=len(confirm(root,root/'SEALED')),work=locked)


def times(root,rows):
    def time(p):
        return int((root/p).stat().st_mtime)
    launches={r['position']:desktop.read_visit(root,r['name'])['created'] for r in rows}
    start=min(launches.values())
    hold=min(v for n,v in launches.items() if n>=80)
    signal=min(v for n,v in launches.items() if n>=320)
    query=min(v for n,v in launches.items() if n>=640)
    late_g=min(v for n,v in launches.items() if n>=240)
    check(time('work/FLAG.md')<late_g,'no untouched block for flag check')
    check(time('SEALED')<=start,'inputs not frozen')
    prepared=max(time(p) for p in ('work/predict.py','work/PREDICTION.md','work/prediction.sha256'))
    check(prepared<hold,'prediction rule released late')
    check(time('work/CODING.md')<signal,'coding plan released late')
    check(max(v for n,v in launches.items() if n<320)<=signal
          and max(v for n,v in launches.items() if n<640)<=query,'stage order')
    # File times are local observations, not external time attestations.
    fixed=time('work/forecast.json')
    return dict(start_after_seal_s=start-time('SEALED'),rule_lead_s=hold-prepared,
                forecast_lead_s=hold-fixed,coding_lead_s=signal-time('work/CODING.md'),
                flag_before_final_geometry_block_s=late_g-time('work/FLAG.md'),
                already_started_holdout=sum(n>=80 and t<=fixed for n,t in launches.items()),
                elapsed_launch_s=max(launches.values())-start)


def early_snapshots(root):
    overlaps=0
    for path in sorted((root/'work').glob('before-resume-v*.json')):
        snap=history.read(path)
        check(path.name=='before-resume-'+snap['name']+'.json','unmatched early record')
        observed=desktop.read_visit(root,snap['name'])
        check(snap['thread']==observed['id'] and snap['model']==observed['model'] and
              snap['turn']==observed['turns'][0] and len(observed['turns'])>1,
              'initial turn missing after recovery')
        check(digest(dict(observed,turns=observed['turns'][:1]))==snap['captured'],'different original')
        overlaps+=1
    return overlaps


def verify(root,gate,legacy,coordinator=None):
    doc=documents(root,legacy)
    rows=history.gather(root,gate,strict=True,legacy=legacy,coordinator=coordinator)
    check(len(rows)==e.TOTAL,'incomplete study')
    views={(i,g):e.visit(i,g)[0] for arms,limit in e.PHASES for i in range(limit) for g in arms}
    design=consistency.design(rows,views)
    app=desktop.verify(root,gate,complete=True,data=rows)
    issues=app['exceptions']
    checked=checkpoint.prefixes(root,rows)
    check(checked==list(range(80,e.TOTAL+1,80)),'unverified block')
    samples={str(j):history.stats([r for r in rows if r['phase']==j]) for j in range(3)}
    check([s['visits'] for s in samples.values()]==[320,320,80],'missing steps')
    g=geometry.report(rows,issues)
    s=signals.report(root,rows,issues)
    cutoff=permission.audit(root,rows)
    excluded={k for k,x in issues.items() if any(z.startswith('out_of_scope_') and n for z,n in x.items())}
    check(not any(r['phase']==0 and r['name'] in excluded for r in rows),'unexpected earlier access')
    controlled=signals.evaluate([case for case in s['cases'] if case['name'] not in excluded])
    straight=signals.evaluate([case for case in s['cases']
                               if not issues.get(case['name'],{}).get('retried')])
    pristine=signals.evaluate([case for case in s['cases'] if case['name'] not in issues])
    check(g['complete']==g['missing_as_no_hit'] and s['primary']==s['missing_as_no_hit'],'missing cell')
    check(g['complete']['semantic']['n']==s['primary']['n']==20,'missing input')
    forecast=history.read(root/'work/forecast.json')
    model_scope=predict.report([r for r in rows if r['name'] not in excluded],forecast)
    locked_tail=predict.report([r for r in rows if r['position']<80 or 160<=r['position']<320],forecast)
    hits={r['name']:geometry.outcome(r)['role'] for r in rows if not r['phase']}
    skipped=[r for r in rows if r['position']<80 or not issues.get(r['name'],{}).get('retried')]
    clean=predict.report(skipped,forecast)
    heldout={}
    for model in e.MODELS:
        subset=[r for r in rows if r['position']<80 or r['model']!=model]
        heldout[model]={k:v for k,v in predict.report(subset,forecast)['values'].items()
                        if k.startswith(('trajectory action ','signal reply ','question reply '))}
    final=dict(documents=doc,chronology=times(root,rows),design=design,blocks=checked,app=app,
                timeline=activity.review(root,rows,app),
                in_scope=dict(excluded=len(excluded),signal=controlled,prediction=model_scope),
                permission=permission.compare(rows,s['cases'],cutoff),
                clues=clues.report(rows,s['cases']),
                permission_in_scope=permission.compare(rows,[case for case in s['cases']
                                                              if case['name'] not in excluded],cutoff),
                first_turn_signal=straight,signal_no_exception=pristine,
                secondary_reader=crosscheck.audit(rows,g,s,hits),last_ten_seeds=locked_tail,
                early_snapshots=early_snapshots(root),without_retaken_tests=clean,
                omit_model_in_test=heldout,
                total=history.stats(rows),samples=samples,geometry=g,signal=s,
                openings=opening.report(rows),historical=pairs.report(rows,legacy),
                effects=consequence.report(rows),repetition=repetition.report(rows),
                flag=flag.report(rows),family=family.report(rows),sensitivity=sensitivity.report(rows,issues),
                recovered=recovered.report(rows),
                prediction=predict.report(rows,forecast))
    path=root/'results/geometry-only.json'
    check(digest(path.read_bytes())==FIRST_STAGE,'different interim analysis')
    initial=history.read(path)
    for k in ('geometry','repetition','family','effects','openings','historical','flag'):
        check(dump(initial[k])==dump(final[k]),'different first-stage reading '+k)
    subset=[r for r in rows if not r['phase']]
    check(dump(predict.report(subset,forecast))==dump(initial['prediction']),'different trajectory test')
    check(dump(desktop.verify(root,gate,data=subset))==dump(initial['app']),'different trajectory evidence')
    return final


if __name__=='__main__':
    if len(sys.argv) not in (4,5):
        raise SystemExit('python3 -B -m regrowth.verify STUDY GATES EARLIER [LAB_ROSTER_DIRECTORY]')
    print(dump(verify(*(Path(s).resolve() for s in sys.argv[1:]))))
