"""Read-only: independent decisions, then exact replay of every stored stream."""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
from contextlib import redirect_stdout
from io import StringIO
import audit
from film import generate, write
from unseen import new, extra
from tally import read, stats
from search import search
from probes import probes
from cadence import cadence
from layouts import all_layouts


def compare(name, rows):
    buf = StringIO()
    with redirect_stdout(buf):
        write(rows)
    assert buf.getvalue().encode() == Path(name+'.jsonl').read_bytes(), name


def main():
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    audit.audit()
    print('independent checks passed', flush=True)
    compare('first', generate())
    compare('second', new())
    first, second = read('first.jsonl'), read('second.jsonl')
    compare('first_counts', stats(first, 12))
    compare('second_counts', stats(second, 15)+list(extra(first))+list(extra(second)))
    compare('search', search())
    compare('probes', probes())
    compare('cadence', cadence())
    compare('layouts', all_layouts())
    print('verified')


if __name__ == '__main__':
    main()
