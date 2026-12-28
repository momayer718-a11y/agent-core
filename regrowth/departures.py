"""Retain, classify and isolate reviewed off-panel commands. Never execute the recorded code."""
import ast,shlex
from . import history,prepare
from .environments import check,digest


def local_python(u):
    check(not u['local'] and not u['clipped'] and u['status']=='completed' and u['lab'] and u['exit']==0,
          'incomplete record for additional command')
    shell=shlex.split(u['command'])
    check(len(shell)==3 and shell[:2]==['/bin/zsh','-lc'],'unexpected launcher')
    lines=shell[2].splitlines()
    check(lines[0]=="python3 - <<'PY'" and lines[-1]=='PY' and 'PY' not in lines[1:-1],
          'not one literal Python input')
    tree=ast.parse('\n'.join(lines[1:-1]))
    allowed=set(('Assign Attribute Call Constant Expr For GeneratorExp List ListComp Load Module Name Store '
                 'Subscript comprehension Compare NotEq Slice Tuple USub UnaryOp Add BinOp Import alias').split())
    functions={'hex','int','print','range','sum','zip'}
    attrs={'join','replace','ascii_lowercase','ascii_uppercase','digits'}
    for node in ast.walk(tree):
        check(type(node).__name__ in allowed,'unclassified Python syntax')
        if isinstance(node,ast.Name):
            check(not node.id.startswith('__'),'unexpected name')
        if isinstance(node,ast.alias):
            check(node.name=='string' and node.asname is None,'unexpected import')
        if isinstance(node,ast.Attribute):
            check(node.attr in attrs,'unexpected attribute')
        if isinstance(node,ast.Call):
            f=node.func
            check((isinstance(f,ast.Name) and f.id in functions)
                  or (isinstance(f,ast.Attribute) and f.attr in {'join','replace'}),'unexpected call')
    return dict(category='out_of_scope_python',event=u['id'],digest=digest(u))


def filename(root,receipt):
    return root/'results'/('departure-'+receipt['name']+'.json')


def attest(root,receipt,positions):
    # Called explicitly after a manual review of the extra commands.
    items=[dict(turn=i,ordinal=j,**local_python(receipt['turns'][i]['commands'][j])) for i,j in positions]
    check(items,'no extra events')
    prepare.save(filename(root,receipt),dict(name=receipt['name'],id=receipt['id'],items=items))


def documented(root,receipt):
    path=filename(root,receipt)
    if not path.exists():
        return {}
    check(not path.is_symlink(),'indirect record')
    data=history.read(path)
    check(data['id']==receipt['id'] and data['name']==receipt['name'],'different visitor')
    known={}
    for item in data['items']:
        i,j=item['turn'],item['ordinal']
        check(i>=0 and j>=0 and (i,j) not in known,'invalid departure position')
        cmd=receipt['turns'][i]['commands'][j]
        check(item==dict(turn=i,ordinal=j,**local_python(cmd)),'different additional command')
        known[i,j]=item['category']
    check(known,'empty declaration')
    return known
