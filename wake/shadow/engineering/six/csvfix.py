"""Use the registered measurements with a corrected CSV writer."""

from contextlib import contextmanager
import csv
import io

import measures


def table(header, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header.split())
    writer.writerows(rows)
    return buffer.getvalue()


@contextmanager
def output():
    """For the sequential replay only. Restore the binding after each call."""
    original = measures.table
    try:
        measures.table = table
        yield
    finally:
        measures.table = original


def develop():
    with output():
        return measures.develop()


if __name__ == "__main__":
    print(develop()["dev_totals.csv"], end="")
