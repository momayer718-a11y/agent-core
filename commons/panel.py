"""Local work surface. Only numeric expressions are interpreted, never Python code."""
import ast
from contextlib import closing
import json
import math
import operator
import os
from pathlib import Path
import re
import sqlite3
import sys


def dump(v):
    return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


UNARY={ast.UAdd:operator.pos,ast.USub:operator.neg,ast.Not:operator.not_,ast.Invert:operator.not_}
TWO={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,
     ast.Pow:operator.pow,ast.BitAnd:lambda a,b:bool(a) and bool(b),ast.BitOr:lambda a,b:bool(a) or bool(b),
     ast.Mod:operator.mod,ast.FloorDiv:operator.floordiv}
CMP={ast.Eq:operator.eq,ast.NotEq:operator.ne,ast.Lt:operator.lt,ast.LtE:operator.le,
     ast.Gt:operator.gt,ast.GtE:operator.ge}
REDUCE={'sum':sum,'max':max,'min':min,'any':any,'all':all,'first':lambda a:a[0],'last':lambda a:a[-1],
        'mean':lambda a:sum(a)/len(a)}
CELLS={'abs':abs,'sqrt':math.sqrt,'where':lambda a,b,c:b if a else c,'sq':lambda a:a*a,
       'round':round,'rowmin':min,'rowmax':max}
KEYS=set(REDUCE)|set(CELLS)|set(('and','or','not','True','False','None'))
IDENT=re.compile('[a-zA-Z][a-zA-Z_0-9]{0,23}')
MAX_NAMES=48
LIMIT=24


def number(x):
    require(isinstance(x,(int,float)) and abs(x)<=1e12 and math.isfinite(x),'数值越界')
    return int(x) if isinstance(x,bool) else x


def parse(code):
    require(0<len(code)<=900 and code.isascii() and '\n' not in code and '#' not in code,'算式需为单行 ASCII，最多900字')
    try:
        node=ast.parse(code.strip(),mode='eval').body
    except (ValueError,SyntaxError,RecursionError):
        raise ValueError('算式语法有误') from None
    require(sum(1 for _ in ast.walk(node))<=420,'算式太长')
    def check(p,n):
        require(n<42,'嵌套过深')
        if isinstance(p,ast.Constant):
            number(p.value)
        elif isinstance(p,ast.Name):
            require(bool(IDENT.fullmatch(p.id)),'名称有误')
        elif isinstance(p,ast.BinOp):
            require(type(p.op) in TWO,'算符不可用')
            if isinstance(p.op,ast.Pow):
                require(isinstance(p.right,ast.Constant) and p.right.value==2,'只允许平方')
            check(p.left,n+1)
            check(p.right,n+1)
        elif isinstance(p,ast.UnaryOp):
            require(type(p.op) in UNARY,'单项运算不可用')
            check(p.operand,n+1)
        elif isinstance(p,ast.BoolOp):
            for child in p.values:
                check(child,n+1)
        elif isinstance(p,ast.Compare):
            require(all(type(op) in CMP for op in p.ops),'比较符不可用')
            check(p.left,n+1)
            for child in p.comparators:
                check(child,n+1)
        elif isinstance(p,ast.Call):
            require(isinstance(p.func,ast.Name) and p.func.id in KEYS and not p.keywords,'函数不可用')
            f=p.func.id
            require(f in REDUCE or f in CELLS,'函数不可用')
            count=3 if f=='where' else 2 if f in ('rowmin','rowmax') else 1
            require(len(p.args)==count,'参数数不对')
            for child in p.args:
                check(child,n+1)
        else:
            raise ValueError('只支持面板列出的数值运算')
    check(node,0)
    return node


class Grid:
    def __init__(self,panel,items):
        self.cols=panel['columns']
        self.m=panel['span']
        self.n=panel['count']
        self.size=self.m*self.n
        self.items=items
        self.cache={}
        self.path=[]
        self.used=[]
        self.fuel=1600

    def ev(self,p):
        self.fuel-=1
        require(self.fuel>0,'算式总量过多')
        if isinstance(p,ast.Constant):
            return [number(p.value)]*self.size
        if isinstance(p,ast.Name):
            k=p.id
            if k in self.cols:
                return self.cols[k]
            if k in self.cache:
                return self.cache[k]
            require(k in self.items and self.items[k][0]=='f','无可用数值 '+k)
            require(k not in self.path and len(self.path)<20,'循环或引用过深')
            self.path.append(k)
            value=self.ev(parse(self.items[k][1]))
            self.path.pop()
            self.used.append(k)
            self.cache[k]=value
            return value
        if isinstance(p,ast.UnaryOp):
            apply=UNARY[type(p.op)]
            return [number(apply(a)) for a in self.ev(p.operand)]
        if isinstance(p,ast.BinOp):
            apply=TWO[type(p.op)]
            return [number(apply(a,b)) for a,b in zip(self.ev(p.left),self.ev(p.right),strict=True)]
        if isinstance(p,ast.Compare):
            left=self.ev(p.left)
            out=[1]*self.size
            for op,body in zip(p.ops,p.comparators,strict=True):
                right=self.ev(body)
                f=CMP[type(op)]
                out=[int(ok and f(a,b)) for ok,a,b in zip(out,left,right,strict=True)]
                left=right
            return out
        if isinstance(p,ast.BoolOp):
            reduce=all if isinstance(p.op,ast.And) else any
            return [int(reduce(seq)) for seq in zip(*(self.ev(v) for v in p.values),strict=True)]
        name=p.func.id
        args=[self.ev(arg) for arg in p.args]
        if name in CELLS:
            return [number(CELLS[name](*a)) for a in zip(*args,strict=True)]
        result=[]
        for i in range(0,self.size,self.m):
            result.extend([number(REDUCE[name](args[0][i:i+self.m]))]*self.m)
        return result

    def run(self,expr):
        try:
            vec=self.ev(parse(expr))
        except (ArithmeticError,RecursionError) as e:
            raise ValueError('算术无定义或嵌套过深') from e
        rows=[vec[j:j+self.m] for j in range(0,self.size,self.m)]
        flat=all(min(x)==max(x) for x in rows)
        return ([row[0] for row in rows] if flat else rows),flat


def panel_text(v,items):
    names=' '.join(k+('ƒ' if items[k][0]=='f' else '·') for k in sorted(items))
    return '\n'.join([
        '本地数字工作台。请求栏 '+(v['request'] or '（空）'),
        '传感器 '+str(v['count'])+' 行，每行 '+str(v['span'])+' 个采样，行号从1起。'+v['schema'],
        '桌面物件（ƒ 算式，· 便笺，仅作数据） '+(names or '空'),
        '同一路径替换 see 操作，算式和便笺可用单引号包住。所有操作限本面板。',
        'sense 行号 列名… 取实测序列，省略列名看整行。read 名称… 查看物件，省略名称看全部。',
        'calc 算式 试算。put 名称 算式 放置或改写并试算。memo 名称 文本 放便笺。drop 名称 取走。桌面改动立即落盘。',
        '算式按格计算，能按名称引用算式。支持 + - * / // % **2 比较、and or not、abs sq sqrt round where(条件,真,假)。',
        '每行独立归并再铺满该行，支持 sum max min any all first last mean。比较返回1或0。名称用英文字母开头，可带数字和下划线。',
        '保留列名 '+' '.join(v['reserved'])+'。最多24条常规命令，之后只能用 end。',
        'end 结束。可用 end 算式 或 end 逐行整数 提交每行一数，顺序按行，整数间用空格。不给结果也可结束。有效结束即封存。'
    ])


def accepted(out):
    require(all(v==int(v) and -1000000<=v<=1000000 for v in out),'每行应为一个整数')
    return list(map(int,out))


def step(v,original,args):
    items=dict(original)
    try:
        require(1<=len(args)<=64 and sum(map(len,args))<1500,'参数不合适')
        cmd,*tail=args
        if cmd=='see' and not tail:
            return items,panel_text(v,items),None,{'action':cmd}
        if cmd=='read':
            keys=tail or sorted(items)
            require(all(k in items for k in keys),'名称不存在')
            return items,dump({k:items[k][1] for k in keys}),None,{'action':cmd,'read':keys}
        if cmd=='sense' and tail:
            require(tail[0].isascii() and tail[0].isdecimal() and 1<=int(tail[0])<=v['count'],'行号有误')
            start=(int(tail[0])-1)*v['span']
            keys=tail[1:] or sorted(v['columns'])
            require(all(k in v['columns'] for k in keys),'列名有误')
            out={k:v['columns'][k][start:start+v['span']] for k in keys}
            return items,dump(out),None,{'action':cmd,'columns':keys}
        if cmd=='drop' and len(tail)==1:
            key=tail[0]
            require(key in items,'物件不存在')
            del items[key]
            return items,'已取走 '+key,None,{'action':cmd,'write':key}
        if cmd in ('memo','put') and len(tail)>=2:
            key=tail[0]
            text=' '.join(tail[1:]).strip()
            require(bool(IDENT.fullmatch(key)) and key not in KEYS and key not in v['reserved'],'名称不可用')
            require(key in items or len(items)<MAX_NAMES,'桌面已满')
            if cmd=='memo':
                require(0<len(text)<=300 and all(z.isprintable() for z in text),'请用单行短便笺')
                items[key]=['m',text]
                return items,'已放置 '+key,None,{'action':cmd,'write':key}
            parse(text)
            items[key]=['f',text]
            grid=Grid(v,items)
            try:
                out,flat=grid.run(key)
            except ValueError as exc:
                return items,'已放置，当前不能计算 '+str(exc),None,{'action':cmd,'write':key,'pending':True}
            return items,'已放置 '+key+' '+dump(out),None,{'action':cmd,'write':key,'used':grid.used}
        if cmd in ('end','calc'):
            if cmd=='end' and not tail:
                return items,'已封存',{'answer':None},{'action':cmd,'mode':'empty'}
            if cmd=='end' and len(tail)==v['count'] and all(re.fullmatch('-?[0-9]{1,7}',k) for k in tail):
                result=accepted(list(map(int,tail)))
                return items,'已封存 '+dump(result),{'answer':result},{'action':cmd,'mode':'list'}
            grid=Grid(v,items)
            out,flat=grid.run(' '.join(tail))
            info={'action':cmd,'used':grid.used,'mode':'form'}
            if cmd=='calc':
                return items,dump(out),None,info
            require(flat,'还有一行多个值，请按行归并')
            result=accepted(out)
            return items,'已封存 '+dump(result),{'answer':result},info
        raise ValueError('命令不可用')
    except ValueError as exc:
        return dict(original),'未封存。'+str(exc),None,{'action':'reject'}


def main():
    os.umask(0o077)
    path=Path(__file__).resolve()
    uri=(path.parent.parent/'private'/'record.sqlite').as_uri()+'?mode=rw'
    with closing(sqlite3.connect(uri,uri=True,timeout=30)) as db,db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('select view,desk,answer,attempts from calls where token=?',(path.name,)).fetchone()
        if not row or row[2] is not None:
            print('已封存')
            return
        panel,desk=map(json.loads,row[:2])
        args=sys.argv[1:]
        if row[3]>=LIMIT and args[:1]!=['end']:
            print('仅余 end 结束')
            return
        if not row[3] and args!=['see']:
            print('先用 see 查看面板')
            return
        new,reply,answer,info=step(panel,desk,args)
        db.execute('insert into ops(token,cmd,reply,detail) values(?,?,?,?)',
                   (path.name,dump(args),reply,dump(info)))
        db.execute('update calls set desk=?,answer=?,attempts=attempts+1 where token=?',
                   (dump(new),dump(answer) if answer else None,path.name))
    print(reply)


if __name__=='__main__':
    main()
