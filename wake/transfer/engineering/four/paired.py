"""Match each run to its full recording before comparing time or attribution."""

from collections import Counter
from contextlib import ExitStack
from pathlib import Path
import csv

ROOT = Path(__file__).resolve().parent
MODES = ("direct","late","missing","alternate","reverse","noise","shadow")
SAME = ("rule","swap","word","physical","split","T")
SAME_HISTORY = ("visible","first_choices","at_T","last","loss_times","partial_path","positive_path")
FIELDS = ("runs","with_T","answered","wrong","also_direct","extra","lost","same_start","later_start",
          "earlier_start","wrong_then_lost","wrong_standing","clean_final","overlap_phases")


def named(row):
    return row["at_T"][1] in "1357"


def check(ok):
    if not ok:
        raise ValueError("paired mismatch")


def records():
    lines = [("family","condition",*FIELDS)]
    for family in ("tank","tail"):
        counts = {mode:Counter() for mode in MODES}
        with ExitStack() as stack:
            tables = [csv.DictReader(stack.enter_context(
                (ROOT/(family+"_"+mode+"12.csv")).open(encoding="utf-8"))) for mode in MODES]
            for batch in zip(*tables,strict=True):
                base = batch[0]
                phase_overlap = named(batch[3]) and named(batch[4])
                for mode,row in zip(MODES,batch,strict=True):
                    c = counts[mode]
                    check(all(row[k]==base[k] for k in SAME))
                    if mode=="shadow":
                        check(all(row[k]==base[k] for k in SAME_HISTORY))
                    else:
                        check(row["influence"]==base["influence"])
                    c["runs"] += 1
                    if row["T"]=="0":
                        c["clean_final"] += row["last"][1] in "1357"
                        continue
                    c["with_T"] += 1
                    if mode in ("alternate","reverse"):
                        check(row["visible"]=="0" and row["at_T"][0]=="?")
                        c["overlap_phases"] += phase_overlap
                    if named(base) and not named(row):
                        c["lost"] += 1
                    if not named(row):
                        continue
                    c["answered"] += 1
                    target = {"A":"35","B":"53","or":"77","and":"11"}[row["rule"]][int(row["swap"])]
                    wrong = mode=="shadow" or row["at_T"][1]!=target
                    c["wrong"] += wrong
                    if wrong:
                        c["wrong_then_lost" if row["loss_times"][1]!="0" else "wrong_standing"] += 1
                    if mode in ("late","alternate","reverse","missing"):
                        check(not wrong and named(base) and row["at_T"][1]==base["at_T"][1])
                    if not named(base):
                        c["extra"] += 1
                        continue
                    c["also_direct"] += 1
                    delta = int(row["first_choices"][1],16)-int(base["first_choices"][1],16)
                    if mode in ("late","alternate","reverse"):
                        check(delta>=0)
                    c["same_start" if not delta else "later_start" if delta>0 else "earlier_start"] += 1
        for mode,c in counts.items():
            check(c["runs"]==32768)
            lines.append((family,mode,*(c[k] for k in FIELDS)))
    return "".join(",".join(map(str,line))+"\n" for line in lines)


if __name__=="__main__":
    data = records()
    with (ROOT/"paired.csv").open("x",encoding="utf-8") as f:
        f.write(data)
    print(data,end="")
