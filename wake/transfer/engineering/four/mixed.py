"""Add two passive off-request contacts to the two ordinary inventory lines."""

from itertools import product
import json
import subprocess
import sys

from devices import FUNCTIONS, NEXT, Pair, SPARSE, effects, encode, operator
from dispatch import Book, ROOT, Trial, packed, rounds, save
from transfer import view

SETUPS = ("mixed","cross")
MODES = ("direct","alternate","reverse")


class Contacts:
    def __init__(self, wiring, rule, swap):
        self.stock = Pair("tank",NEXT["tank"])
        self.residual = Pair("tail",NEXT["tail"])
        self.wiring = wiring
        self.rule = rule
        self.swap = swap

    def operate(self,t,q):
        feed = self.stock.tick(t,q)
        idle = self.residual.tick(t,q)
        if self.wiring=="cross":
            idle = idle[::-1]
        a,b = feed if q else idle
        if self.swap:
            a,b = b,a
        y = operator(self.rule,self.swap,"direct",(),a,b)
        truth = effects(self.rule,self.swap,"direct",())
        if ((truth >> (3-2*a-b)) & 1)!=y:
            raise ValueError("contact mismatch")
        return a,b,y,truth


def history(wiring,rule,swap):
    unit = Contacts(wiring,rule,swap)
    return "".join(encode(int(q),*unit.operate(t,int(q))[:3]) for t,q in enumerate(SPARSE,1))


def records():
    book = Book(12)
    for wiring in SETUPS:
        tapes = {history(wiring,g,s) for g,s in product(FUNCTIONS,range(2))}
        if len(tapes)!=1:
            raise ValueError("inconsistent baseline")
        tape = tapes.pop()
        cmd = [sys.executable,"-I","-B",str(ROOT/"reader.py")]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as sub:
            print(packed(tape),file=sub.stdin,flush=True)
            old,permitted = json.loads(sub.stdout.readline())
            for mode,rule,swap in product(MODES,FUNCTIONS,range(2)):
                book.training.append((wiring,mode,rule,swap,tape,"".join(map(str,old)),permitted))
                tasks = [Trial(format(i,"012b"),Contacts(wiring,rule,swap)) for i in range(4096)]
                rounds(sub,wiring,mode,rule,swap,tasks,old,12,view,book)
                for task in tasks:
                    book.add(wiring,mode,rule,swap,task)
                del tasks
            sub.stdin.close()
            if sub.wait():
                raise RuntimeError("observer failed")
    return {"mix_"+name:data for name,data in book.records().items()}


if __name__=="__main__":
    save(records())
