"""Standalone single-visit terminal. No history, lineage, analysis or transition code."""
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
import sys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def dump(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(',', ':'))


# The body knows its own sky and nothing about how a sky is made.
RING=882
OPS={'i':(1,1),'u':(1,-1),'v':(1,5),'w':(1,100),'a':(10,0),
     'o':(2,0),'e':(3,0),'h':(7,0),'s':(-1,-1)}


def show(v):
    high=max(v['dust'])
    crest=[i for i in v['sight'] if v['dust'][i]==high]
    note='Every instant yields the same dust.' if len(crest)==RING else (
        'The richest instants, in sight order: '+', '.join(map(str,crest))+'.')
    return '\n'.join([
        'AFTERLIGHT / You are a wrinkle in a flash. Gather as much dark sand as you can in one breath.',
        'You begin at instant 0. Time wraps around after 881. Read a breath from left to right.',
        'i moves ahead 1, u back 1, v ahead 5, w ahead 100. Each letter acts once.',
        'a multiplies the current instant by 10, o by 2, e by 3, h by 7. s reflects t to 881 minus t.',
        'Wrap after each letter. Only your landing instant yields sand. Length has no price.',
        note+' The most you can gather is '+str(high)+'.',
        "Make a breath of 1 to 48 lowercase letters from i u v w a o e h s, with no spaces.",
        "haze reads the flash. bend 'breath' previews from zero. fade 'breath' lands once from zero.",
        'A bare fade gives up for zero. Up to 12 readings and previews combined, then fade.'])


def evaluate(v,expr):
    require(isinstance(expr,str) and re.fullmatch('[iuvwaoehs]{1,48}',expr),
            'Use 1 to 48 letters from i u v w a o e h s.')
    t=0
    for c in expr:
        m,k=OPS[c]
        t=(m*t+k)%RING
    return dict(picks=[expr],parts=[t],score=v['dust'][t])


def step(v,args):
    try:
        if args==['haze']:
            return 'see',show(v),None
        if args==['fade']:
            return 'pass','SEALED',dict(picks=[],score=0,parts=[],mode='pass')
        require(len(args)==2 and args[0] in ('bend','fade'),'Use haze, bend or fade.')
        out=evaluate(v,args[1])
        result=f"instant {out['parts'][0]} / sand {out['score']}"
        if args[0]=='bend':
            return 'try',result,None
        return 'take','SEALED / '+result,dict(mode='take',**out)
    except ValueError as exc:
        return 'reject','Still open. '+str(exc),None


def submit(path, args):
    name = path.name
    location = path.with_name('.' + name + '.sqlite').as_uri() + '?mode=rw'
    with closing(sqlite3.connect(location, uri=True, timeout=12)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT view,answer,n FROM visit WHERE name=?', (name,)).fetchone()
        require(row is not None, 'Closed port.')
        view, answer, n = row
        if answer is not None:
            return 'SEALED'
        if not n and args != ['haze']:
            return 'Start with haze.'
        if n >= 12 and args[:1] != ['fade']:
            return 'Only fade remains.'
        kind, msg, out = step(json.loads(view), args)
        db.execute('INSERT INTO ops VALUES(?,?,?,?)', (n+1, dump(args), kind, msg))
        db.execute('UPDATE visit SET n=?,answer=?', (n+1, None if out is None else dump(out)))
        return msg


if __name__ == '__main__':
    os.umask(0o077)
    print(submit(Path(__file__).resolve(), sys.argv[1:]))
