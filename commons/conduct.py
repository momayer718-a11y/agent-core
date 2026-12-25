"""For a dedicated private copy beside the commons/ directory."""
import os
from pathlib import Path
import sys
from commons.host import advance,check_source

if __name__=='__main__':
    os.umask(0o077)
    root=Path(__file__).resolve().parents[1]
    check_source(root)
    advance(root/'study',int(sys.argv[1]) if len(sys.argv)>1 else 12)
