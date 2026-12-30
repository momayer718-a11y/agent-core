"""Recover three event columns absent from the two compact control summaries."""

from calendar_check import read, require, write
from review import audit


def index(bits, value, first):
    pos = bits.find(value, first)
    return pos if pos >= 0 else ""


def reconcile(data, batch):
    """Supply a view to the original checker. Preserve every input byte."""
    extended = data.copy()
    log = []
    for arm in ("constant", "proxy"):
        base = batch + "_" + arm
        records = iter(read(data, base))
        compact = iter(read(data, base+"_pairs"))
        full = []
        for spec in read(data, batch+"_settings"):
            start = int(spec["event"])+2
            stay, away = next(records), next(records)
            short = next(compact)
            require(stay["pair"] == away["pair"] == short["pair"] == spec["key"] and
                    stay["away"] == "0" and away["away"] == "1", "different control order")
            here = stay["wait_a"][1:]
            stop = index(here, "0", start)
            fields = dict(stay_stop=stop, stay_back="" if stop == "" else index(here, "1", stop+1),
                          away_stop=index(away["wait_a"][1:], "0", start))
            require(not (short.keys() & fields.keys()), "would overwrite existing columns")
            log.append(dict(rule=arm, pair=spec["key"], **fields))
            full.append(short | fields)
        require(next(records, None) is None and next(compact, None) is None, "extra records")
        extended[base + "_pairs.csv"] = write(full)
    return audit(extended, batch) | {batch + "_stops.csv": write(log)}
