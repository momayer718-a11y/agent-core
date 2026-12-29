"""Reproduce the two cart studies with separate in-flight queues."""
from collections import Counter
from runner import job
from tables import read, table, launch


def run(write=False):
    out=job("again")
    for key,name in [("D","cart"),("B","rounds"),("T","change"),("M","shapes")]:
        actual=out[key]
        expected=[list(v.values()) for v in read(name)]
        assert len(expected)==len(actual)
        for j,(a,b) in enumerate(zip(actual,expected)):
            assert a==b,(name,j,a,b)
        print("Arrival queue replication",name,len(actual),flush=True)
    unknown=out["X"]
    assert len(unknown)==1624
    table("extra","n word d cap h prior phase period pre_after period_after side mirror",unknown,write)
    table("extend","strict_f strict_i target_f target_i open_f open_i phases_f phases_i compared",
          out["L"],write)
    print(out["L"],"reclassified",Counter(tuple(x[-2:]) for x in unknown),
          "largest",max(int(q[8])+int(q[9]) for q in unknown))


if __name__=="__main__":
    launch(run)
