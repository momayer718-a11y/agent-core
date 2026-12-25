"""Read a previous sealed experiment and an archived local preflight-only batch."""
from pathlib import Path
import os
import sys
from .material import prepare
from .panel import dump

if __name__=='__main__':
    os.umask(0o077)
    source,previous,base=(Path(p).resolve() for p in sys.argv[1:])
    data,refs=prepare(source,previous)
    for name,obj in [('board',data),('provenance',refs)]:
        with (base/(name+'.json')).open('x') as f:
            f.write(dump(obj)+'\n')
