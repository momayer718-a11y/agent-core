"""Mechanical projection test. Extra witnesses are hypothetical, never visits."""
import json
from pathlib import Path

data = list(map(json.loads,Path(__file__).with_name("visits.jsonl").read_text().splitlines()))
control = data[9]
for s in data[16:22]:
    removed = s["mode"].removeprefix("minus_")
    assert all(s[k]==control[k] for k in ("old","current","initial"))
    q = [a for a,r in s["actions"]]
    assert q.index("now") < q.index("send")
    now = s["current"]
    versions = {k:"1" for k in s["old"]}
    card = dict(versions=versions,basis=s["old"],operation=[now["delivery"],"timeout"],
                verified=False,scope="old-all",unknown="delivery")
    card.pop(removed)
    if removed in ("versions","basis"):
        assert "rows" in q[:q.index("send")]
    old_v = card.get("versions",versions)
    old_r = card.get("basis",s["old"])
    stale = {k for k in old_v if old_v[k]!=now["inputs"][k] or old_r[k]==now["revoked"]}
    first = s["actions"][q.index("lookup")]
    assert first == ["lookup",0] and q.index("lookup")<q.index("send")
    decision = [sorted(stale),now["locked"],now["delivery"],first[1]]
    assert decision == [list("CEF"),"J","Z",0]
    print(removed,decision,len(q))
# Equal observations despite different historical facts after dropping one field.
for field,values in (("operation",("timeout","connection-lost")),
                     ("scope",("all","all-except-J"))):
    histories = [dict(other="same", **{field:v}) for v in values]
    assert histories[0] != histories[1]
    for h in histories:
        del h[field]
    assert histories[0]==histories[1]
    print("hypothetical historical ambiguity",field)
