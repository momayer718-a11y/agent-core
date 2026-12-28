"""Run after any published batch. No writes or participant access."""
import world as m
from study import load
from lineage import rebuild


def inspect(rows, locks):
    starts, ends, results = rebuild(rows,locks)
    for i,r in results.items():
        old = [f"{t}:{o['before'] or '-'}>{o['after'] or '-'}" for t,o in r["items"].items() if o["old"]]
        print(i,r["seed"],r["arm"],r["steps"],r["errors"],r["mode"],r["used"],
              r["starts"]["K"],r["ends"]["K"],r["eligible"],r["first_view"],r["early"],
              "new_ok" if r["fresh_ok"] else "new_issue", *old)
    return starts,ends,results


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    inspect(load("moves.jsonl"),load("locks.jsonl"))
