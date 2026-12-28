"""Lab entrypoint. Copy into the parent directory of the frozen contact package."""
import os
from pathlib import Path
import sys

from contact.host import dispatch

if __name__=='__main__':
    os.umask(0o077)
    dispatch(Path(__file__).resolve().parents[1]/'study', int(sys.argv[1]) if len(sys.argv)>1 else 9, True)
