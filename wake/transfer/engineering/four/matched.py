"""Descriptive pair checks on the registered twelve-tick runs, no new tasks."""

from collections import Counter
from contextlib import ExitStack
from pathlib import Path
import csv

ROOT = Path(__file__).resolve().parent
OUTSIDE = str.maketrans("01234567","01010101")


def records():
    columns = ("same_T","old_only","new_only","both","neither",
               "same_Y","same_Y_old_only","same_Y_new_only","same_Y_both","same_Y_neither")
    lines = [("before","after","rule",*columns,"first_word","T","old_path","new_path")]
    for before,after in (("tank","mix_mixed"),("tail","mix_mixed"),("tank","mix_cross"),
                         ("tail","mix_cross"),("mix_mixed","mix_cross")):
        totals = {gate:Counter() for gate in ("A","B","and","or")}
        samples = {}
        with ExitStack() as stack:
            a,b = [csv.DictReader(stack.enter_context((ROOT/(name+"_direct12.csv")).open(
                encoding="utf-8"))) for name in (before,after)]
            for x,y in zip(a,b,strict=True):
                if any(x[k]!=y[k] for k in ["rule","swap","word"]):
                    raise ValueError("unpaired")
                if x["T"]=="0" or x["T"]!=y["T"]:
                    continue
                gate = x["rule"]
                c = totals[gate]
                c["same_T"] += 1
                hit = x["at_T"][1] in "1357",y["at_T"][1] in "1357"
                key = {(True,False):"old_only",(False,True):"new_only",
                       (True,True):"both",(False,False):"neither"}[hit]
                c[key] += 1
                if x["physical"].translate(OUTSIDE)!=y["physical"].translate(OUTSIDE):
                    continue
                c["same_Y"] += 1
                c["same_Y_"+key] += 1
                if gate not in samples and key=="new_only":
                    samples[gate] = x["word"],x["T"],x["partial_path"],y["partial_path"]
        for gate,c in totals.items():
            lines.append((before,after,gate,*(c[k] for k in columns),
                          *samples.get(gate,("-","-","-","-"))))
    return "".join(",".join(map(str,line))+"\n" for line in lines)


if __name__=="__main__":
    body = records()
    with (ROOT/"matched.csv").open("x",encoding="utf-8") as f:
        f.write(body)
