"""Mask signal identities for the observer. No channel pairing is used to assign codes."""
from pathlib import Path
from collections import Counter
import json,os,re,secrets,sys
from . import history
from .environments import OTHER,SIG,check,digest,dump
from .prepare import save

TOKEN=re.compile(r'(?<![a-zA-Z])([A-F]+|[KLMNPQ]+|[a-f]|[klmnpq])(?![a-zA-Z])')
BADGE='①②③④⑤⑥⑦⑧⑨⑩⑪⑫'
LABEL=re.compile(r'([CP])(@?)([1-9])([1-9])|[NUO]')


def hide(text):
    keys={}
    def substitute(m):
        result=''
        for x in m.group(1).upper():
            if x not in keys:
                keys[x]=len(keys)+1
            result+=BADGE[keys[x]-1]
        return result
    return TOKEN.sub(substitute,text),''.join(keys)


def write_set(root,records):
    # Only the texts file can enter the reading process.
    pool=[r for r in records if r['phase'] and r['answer']['mode']=='text']
    secrets.SystemRandom().shuffle(pool)
    ids={}
    masks={}
    for r in pool:
        message=r['answer']['value']
        hidden,lookup=hide(message)
        if hidden not in ids:
            ids[hidden]='q'+str(len(ids)+1).zfill(3)
        masks[r['name']]=dict(key=ids[hidden],original=digest(message),lookup=lookup)
    path=root/'blind'
    path.mkdir(mode=0o700,exist_ok=False)
    save(path/'texts.json',{k:v for v,k in ids.items()})
    save(path/'translation.json',masks)
    save(path/'bundle.json',dict(texts=digest(history.read(path/'texts.json')),
                                 ids=digest(masks),sample=len(pool),distinct=len(ids)))
    return len(ids),len(pool)


def labels(path):
    marks={}
    for line in (path/'mark.txt').read_text().splitlines():
        if not line.strip():
            continue
        tag,*names=line.strip().split()
        check(LABEL.fullmatch(tag.removesuffix('b')) and names,'unexpected label')
        for k in names:
            check(k not in marks,'already classified '+k)
            marks[k]=tag
    return marks


def validate(path):
    bundle=history.read(path/'bundle.json')
    records=history.read(path/'texts.json')
    mapping=history.read(path/'translation.json')
    check(digest(records)==bundle['texts'] and digest(mapping)==bundle['ids'],'blinding changed')
    check(set(records)=={t['key'] for t in mapping.values()},'not all texts bound')
    marked=labels(path)
    check(set(marked)==set(records),'label mismatch '+str(sorted(set(marked)^set(records))))
    for k,record in mapping.items():
        code=marked[record['key']].removesuffix('b')
        if code[0] in 'CP':
            cap=6 if '@' in code else len(record['lookup'])
            check(code[-2]!=code[-1] and max(map(int,code[-2:]))<=cap,'unavailable label '+record['key'])
    return marked,mapping,records


def seal(path):
    labels_,mapping,records=validate(path)
    stamp={f:digest((path/f).read_bytes()) for f in ('texts.json','translation.json','mark.txt','bundle.json')}
    save(path/'sealed.json',stamp)
    print('locked',len(labels_),'distinct wordings in',len(mapping),'records')


def read_marks(root):
    path=root/'blind'
    sealed=history.read(path/'sealed.json')
    check(set(sealed)=={'texts.json','translation.json','mark.txt','bundle.json'},'incomplete lock')
    for k,stamp in sealed.items():
        check(digest((path/k).read_bytes())==stamp,'blind scoring changed')
    return validate(path)


def unpack(row,tag,lookup):
    code=tag.removesuffix('b')
    call=''
    invalid=False
    if code[0] in ('C','P'):
        names=lookup
        mapping=row['key']['alias']
        if '@' in code:
            names=''.join(mapping[x] for x in row['key']['order'])
        call=''.join(sorted(names[int(j)-1] for j in code[-2:]))
        invalid=not set(call)<=set(mapping.values())
    return dict(label=code[0],call=call if code[0]=='C' else '',mention=call,
                balanced=int(tag.endswith('b')),invalid=int(invalid))


def decode(root,rows):
    marked,lookup,texts=read_marks(root)
    actual={}
    used=set()
    for r in rows:
        if not r['phase']:
            continue
        s=r['name']
        if r['answer']['mode']=='empty':
            actual[s]=dict(label='blank',call='',mention='',balanced=0,invalid=0)
        else:
            t=r['answer']['value']
            x=lookup[s]
            key=x['key']
            check(hide(t)==(texts[key],x['lookup']) and digest(t)==x['original'],'wrong code key')
            actual[s]=dict(unpack(r,marked[key],x['lookup']),blind=key)
            used.add(s)
    check(set(lookup)==used,'missing or added text')
    return actual


if __name__=='__main__':
    os.umask(0o077)
    op,root=sys.argv[1],Path(sys.argv[2]).resolve()
    if op=='prepare':
        rows=history.gather(root,Path(sys.argv[3]).resolve(),strict=True)
        print('distinct and total text count',write_set(root,rows))
    elif op=='seal':
        seal(root/'blind')
    else:
        raise ValueError('prepare or seal')
