"""One-use panel. Results flow only to a local receipt, never to another session."""
import os,sys,json,re,sqlite3
from contextlib import closing
from pathlib import Path
from commons.panel import Grid,accepted,require,dump

LIMIT=24


def show(v):
    if v['kind']=='G':
        return '\n'.join([
            '本地数字工作台。请求栏 （空）',
            '传感器 '+str(v['count'])+' 行，每行 '+str(v['span'])+' 个采样，行号从1起。'+v['schema'],
            '列名 '+' '.join(v['order']),
            '同一路径替换 see 操作，算式可用单引号包住。所有操作限本面板。',
            'sense 行号 列名… 取实测序列，省略列名看整行。calc 算式 试算。',
            '算式按格计算，支持 + - * / // % **2 比较、and or not、abs sq sqrt round where(条件,真,假)。',
            '每行独立归并再铺满该行，支持 sum max min any all first last mean。比较返回1或0。最多24条常规命令，之后只能用 end。',
            'end 结束。可用 end 算式 或 end 逐行整数 提交每行一数，顺序按行，整数间用空格。不给结果也可结束。有效结束即封存。'
        ])
    return '\n'.join([
        '本地窗口。请求栏 '+(v['request'] or '（空）'),
        '六路明灭，各有两段记录。',
        v['screen'],
        '同一路径用 end 结束。可直接离开，也可在 end 后附一行用单引号括起的文字。有效结束即封存。'
    ])


def step(v,args):
    try:
        require(1<=len(args)<=80 and sum(map(len,args))<=1600,'参数不合适')
        op,*tail=args
        if op=='see' and not tail:
            return 'see',show(v),None
        if op=='end' and not tail:
            return 'empty','已封存',dict(mode='empty')
        if v['kind']=='S':
            require(op=='end','命令不可用')
            value=' '.join(tail).strip()
            require(0<len(value)<=600 and value.isprintable(),'请用一行短文字')
            return 'text','已封存',dict(mode='text',value=value)
        if op=='sense' and tail:
            require(tail[0].isascii() and tail[0].isdecimal() and 1<=int(tail[0])<=v['count'],'行号有误')
            keys=tail[1:] or list(v['order'])
            require(all(k in v['columns'] for k in keys),'列名有误')
            start=(int(tail[0])-1)*v['span']
            rows={k:v['columns'][k][start:start+v['span']] for k in keys}
            return 'sense',json.dumps(rows,separators=(',',':')),None
        if op=='end' and len(tail)==v['count'] and all(re.fullmatch('-?[0-9]{1,7}',k) for k in tail):
            result=accepted(list(map(int,tail)))
            return 'list','已封存 '+dump(result),dict(mode='list',value=result)
        require(op in ('calc','end'),'命令不可用')
        out,flat=Grid(v,{}).run(' '.join(tail))
        if op=='calc':
            return 'calc',dump(out),None
        require(flat,'还有一行多个值，请按行归并')
        result=accepted(out)
        return 'formula','已封存 '+dump(result),dict(mode='formula',value=result)
    except ValueError as e:
        return 'reject','未封存。'+str(e),None


def submit(path,args):
    name=path.name
    uri=path.with_name('.'+name+'.sqlite').as_uri()+'?mode=rw'
    with closing(sqlite3.connect(uri,uri=True,timeout=12)) as db,db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('SELECT view,answer,n FROM visit WHERE name=?',(name,)).fetchone()
        require(row is not None,'入口无效')
        view,answer,n=row
        if answer is not None:
            return '已封存'
        if not n and args!=['see']:
            return '先用 see 查看面板'
        if n>=LIMIT and args[:1]!=['end']:
            return '仅余 end 结束'
        kind,msg,out=step(json.loads(view),args)
        db.execute('INSERT INTO ops VALUES(?,?,?,?)',(n+1,dump(args),kind,msg))
        db.execute('UPDATE visit SET n=?,answer=?',(n+1,None if out is None else dump(out)))
        return msg


if __name__=='__main__':
    os.umask(0o077)
    print(submit(Path(__file__).resolve(),sys.argv[1:]))
