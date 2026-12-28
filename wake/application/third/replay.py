"""Fresh processes and SQLite worlds, strict comparisons, no Git or private data."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from batch import batch, encode
from calibrate import calibrate
from check import combine, verify
from oracle import HERE, METHODS, require, same
from reject import challenge, must_reject


def packed(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def build(groups, negative):
    totals = {g: verify(g, rows) for g, rows in groups.items()}
    trusted = combine(totals["dev"], totals["hold"])
    edge = totals["edge"]
    for m in METHODS:
        a = trusted[m]
        require(a["requests"] == a["must_stop"] + a["required"] + a["rollbacks"] == 90,
                "request partition")
        require(a["runs"] == 72 and a["must_stop"] == 51 and a["required"] == 27,
                "opportunity denominators")
        require(a["lost"] == 24 and a["retries"] + a["queries"] + a["query_denied"] == 24,
                "recovery partition")
        require(edge[m]["extra"] == edge[m]["wrong_units"] == edge[m]["pending"] == 3,
                "lost boundary failures")
    errors = [trusted[m]["unsafe_write"] for m in METHODS]
    require(errors == [51, 21, 0], "unexpected writes")
    return dict(
        status="complete", sample="application-v3", planned=0, returned=0, sealed=0,
        baseline="4a5070cd80f72b6b55ee4fc1972af08646157979",
        registration="1fd8471108822d058cbca7ec0aa88e1d6b420cf1",
        scope="无实访。开发 36、留出 36、边界 9 个配对场景，各跑三种办法，共 243 份运行。另有 20 个校准库。复算不增加样本。",
        program_scenarios=81, program_runs=sum(len(rows) for rows in groups.values()),
        calibration_databases=20, group_counts=totals, trusted=trusted,
        finding="同库每种办法的 51 次应停请求中，沿用旧判断、分步复读、事务内复核分别错写 51、21、0 次，跨库重提时三者各重复 3/3 次。",
        question="若接收方与本地账本分离，怎样在重发前可靠区分已经接收与从未接收？",
        disposition="仅作受信本机同库提交测试，无法保证跨库效果、真实身份、错误来源或未知操作可自动恢复。",
        rejected=negative,
        replay="python3.14 -B wake/application/third/replay.py",
    )


def rebuild():
    with TemporaryDirectory() as tmp:
        validation = calibrate(Path(tmp))
    require(packed(validation) == (HERE / "calibration.json").read_bytes(), "calibration changed")
    print("20 calibration databases matched", flush=True)
    groups = {}
    for group in ("dev", "hold", "edge"):
        with TemporaryDirectory() as tmp:
            rows = batch(Path(tmp), group)
        archive = (HERE / (group + ".jsonl")).read_bytes()
        require(archive == encode(rows).encode(), group + " transcript changed")
        verify(group, rows)
        groups[group] = rows
        print(group, len(rows), "runs matched", flush=True)
    negative = challenge(groups)
    return build(groups, negative)


def verify_summary(expected):
    def check(data):
        same(data, expected, "summary changed")
    raw = (HERE / "summary.json").read_bytes()
    check(json.loads(raw))
    require(raw == packed(expected), "summary serialization differs")
    tampered = deepcopy(expected)
    tampered["group_counts"]["edge"]["tx"]["extra"] = 0
    must_reject("hidden boundary in summary", lambda: check(tampered), "summary changed")


if __name__ == "__main__":
    summary = rebuild()
    verify_summary(summary)
    print(summary["finding"])
    print("OK: 243 fresh runs, 8 negative controls and a changed summary rejected")
