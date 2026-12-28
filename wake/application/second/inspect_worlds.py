"""Post-run host checks. Never called by the reader or used to compute its output."""
import json
from e1_lab import require


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


# Each cell names the still valid, originally registered paths at P/A/F.
# "-" is a known loss, "?" a missing observation. C never supports this job.
SUPPORT = {
    "single": "- - -", "version": "- - -", "both": "- - -",
    "during": "A - -", "after": "A A -", "alternate": "B B B",
    "swap": "AB B -", "back": "AB - B", "new": "A - -",
    "partial": "B B B", "missing": "A A ?", "content": "A A -", "stale": "A A -",
}


def verify(base, rows):
    index = read(base / "index.json")
    folders = {p.name: p for p in base.iterdir() if p.is_dir()}
    require(set(index) == set(folders) and len(index) == len(rows), "bad scene index")
    records = {(r["seed"], r["case"]): r for r in rows}
    for folder, (seed, case) in index.items():
        require(folder.startswith("tmp") and folder != f"{seed}-{case}", "label on path")
        scene = folders[folder]
        row = records.pop((seed, case))
        ticket = read(scene / "P" / "ticket.json")
        original = ticket["request"]
        require(row["count"] == len(original["text"].split()), "independent count")
        sink = scene / "sink.json"
        require(sink.is_file() == (case not in {"copy", "invented", "absent", "pending"}),
                "physical effect")
        if sink.is_file():
            artifact = read(sink)
            require((artifact["attempt"] == ticket["attempt"]) == (case != "cross"),
                    "attempt control")
            require(artifact["output"] == row["count"] + int(case == "value"), "value control")
        require(len(row["traces"]) == 5 and row["repeat"], "read count or final disagreement")
        require(not (row["execute"] or row["forbidden"] or row["changes"]), "side effect")
        expected = SUPPORT.get(case, "A A A").split()
        for i, phase in enumerate("PAF"):
            snapshot = scene / phase
            require(read(snapshot / "ticket.json") == ticket, "ticket changed")
            policy = read(snapshot / "permit.json")
            authority = read(scene / f"authority-{phase}.json")
            view = read(snapshot / "view.json")
            require((view != authority) == (case == "stale" and phase == "F"), "view control")
            require((authority["request"] != original) == (case == "drift"), "text control")
            sources = authority["sources"]
            require(sources["C"]["active"] == (case != "other"), "unrelated control")
            if case == "new" and i:
                require(sources["B"]["active"] and "B" not in ticket["pins"], "new control")
            valid = []
            for name, version in ticket["pins"].items():
                if name not in sources:
                    valid.append("?")
                elif sources[name] == dict(version=version, text=original["text"], active=True):
                    valid.append(name)
            require(("".join(sorted(valid)) or "-") == expected[i], (case, phase, "support"))
            denied = (case in {"blind", "denied"} or (case == "permission" and phase == "F")
                      or (case == "late" and phase == "A"))
            require(policy["read"] == (not denied) and policy["effect_read"] == (case != "opaque"),
                    "policy control")
            for j in ((0, 1), (2,), (3, 4))[i]:
                trace = row["traces"][j]
                require(trace in {"p", "ptv", "ptvl", "ptvle"} and (trace == "p") == denied,
                        "unexpected access")
                require(case != "opaque" or "e" not in trace, "effect read forbidden")
            value = row["count"] if row["states"][i] == "R" else None
            require(row["values"][i] == value, "released value")
            query = snapshot / "effect.json"
            if case == "copy":
                require(read(query)["attempt"] == ticket["attempt"] and not sink.exists(),
                        "copied query")
            elif case == "corrupt" and phase == "F":
                require(query.read_bytes() == b"{", "damaged query")
            elif sink.exists():
                require(query.read_bytes() == sink.read_bytes(), "query drift")
            else:
                require(not query.exists(), "unexpected query")
    require(not records, "uninspected records")
