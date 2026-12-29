"""Offline stage verification. Never writes to the source files. Python 3.14 and C++17 for --full."""
import csv
import hashlib
import io
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

if not __debug__:
    raise SystemExit("Run with assertions enabled.")
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
EXPECTED = {
    "CROSS.md": "5d980a1befebe89a94079175787e0a66e93fc48cc1b06f7f49a9ae381c3f126c",
    "PIVOT.md": "2c930a93d8b28d941a7db4efbc0ac5413935e37b289966e09b87d7c57c657495",
    "PLAN.md": "9e5eeb1848e338b90023ce668343ca882dc4955a8ea28300decaccc98ee61582",
    "README.md": "0521242f03278a4e62740e5e629db019386fb4ba4e7171d2711507be9b79e6e2",
    "RETURN.md": "4a409592d0af32f39523339f26abbc01b2afc4f2adfe5b154f439ed86b2e4db9",
    "TEST.md": "a31ace106368b14bde6e1bcdd4b8510a860bf7677da0de399dc2ea54d6efde94",
    "TRIAL.md": "3b25fc0c69b1209ecef87702236c090b8f0a0d8cd107e864fc66790787c491e1",
    "atlas.py": "8bbdb5d88d860825351c83480b9a973c274ae79833484a397f303058c9074158",
    "candidates.csv": "411db599acaa8c1df9ee5e291cf22c1a25bd8734313db61e1dae4f5a7f69d2f1",
    "cases.csv": "50c0f0130c0fd451587b80f51db7c9764b30ad7244c7c2ccf4c09d9a6c878779",
    "check_fan.py": "7da1aa6cd7306b1043894767a1c087e8642933c1be196c89eb7fc4fba286f94b",
    "check_first.py": "dc08f989aa3321a4a5c45c68d7df0188ecf50fa2ffc9017945b89477e1593fd9",
    "check_holdout.py": "ef9f1cbd8c58f041efac7e850a091d9ce7f0037a04574e66a0e75d058a72e223",
    "check_impact.py": "2d26a6118d8b74b6bebe57e24fa9f967c6b9525f776156e2a981b4d9428e9b99",
    "check_opening.py": "923a7a70885dd6c411b85a48485a00b23eaa60fd0b443e2023c75bec4b1db2ae",
    "disks.csv": "bf715f7753116d7652e3ef0c7724d5a6973020c23400558646d90252ed1d579f",
    "eligible.csv": "b799f5da2bc9584c0530baef36d2c9a3d0f07ed4062779ff57ea9a45e70bb250",
    "exempt.csv": "9bd9af2ce92e3f47fbdf9d727167f5359d429854cb35500a9ba2d3ae318b386a",
    "fan.py": "81bc95a4d19c5eaa3190df6f5397e140afe70c7990e0a6c51469d14d75b7a98b",
    "fan_cases.csv": "c5c8cceb586328d1e914963de828a33bfd00fa54064e516f13f18d179728ac92",
    "fan_contrast.csv": "a015a0ee67c6c895bf35ea1485a1da217cef7931319d5cc0d393e53d43775cbf",
    "fan_modes.csv": "94036f06394d3ea6a6246a3a3d0b3a8b2d75373f6042d077dcb74200735ec3fd",
    "fan_runs.csv": "e3c6765db0deea7c22531f02d164de9fdec9b017d803a905c2ca8854d77503b8",
    "fan_symmetry.csv": "0ad2f59d9c9bc9ce1c9c033e59861c0ebb7f415d32b90cb548530226fd12c566",
    "fan_twins.csv": "a2f4e723db062e6e3c5c700353fd735fb5ae871325d7b7cef0d34f9a333bc76d",
    "figure.py": "04c8fd6f296fdd722594dea3c751d7a4fb9d026bb2e952e6749ee37affddef44",
    "first.csv": "1c9c5c9757d39900fff6bcf2e8174f6fab01a59a250564c2083392b9e80f5c4e",
    "first.py": "d65d94a0fd9dd9de97a11a0906fa4cea07e153772bbc7d3078661dbd973a3533",
    "fresh.csv": "7bc3eb849211a6599f10f27ce931703714aac9f9f1bc6043fabaa8c7315e3453",
    "graphs.csv": "b27a0db65814d16aebd7ca8c8f87f9467c75c4d7002c941639b80623d635cd55",
    "held_cases.csv": "6ff6bd62411e4c59db9ec47aa07381bd2a929bafca679025c407b4852773ee03",
    "held_counts.csv": "cff81ec7fa7f6f7bf438b414de814d18229b95506e64dcfb65a66709ef0ad12b",
    "held_ticks.csv": "75514f05698b3098b32a67b86317315f294fca00aeb737a6662c9311b4686f2b",
    "holdout.py": "2f406cefea84553b19085868a3d7d395c104df5080a41153ce2d074679732d73",
    "impact.py": "82f2037cbba2066081a40ac2c3066a197ef95b08f347fb710622f14695ab94d6",
    "intervals.csv": "36f4bb8f42e3f2746d7495fbf6b83966e37a94a2f5c1a951e94f89ecf2f142dc",
    "landings.csv": "abaf96e1619505445c9e251fd2606f9b790bfd814ba8eca9d776f4d636e2b75a",
    "layouts.csv": "24f3dcefc43377567ccc95dd2227a6339e62ea681d0a60a30a52304093a73757",
    "motion.csv": "feb5cced02f22e1778b14b4d6316dd275175c83885cdd96aa13469d61e2f980e",
    "open_cases.csv": "d8db53136d5d1460b4df6612025594d91f4a509ee26a63715930140829da90c5",
    "opening.py": "192c88866c9484156d013c895ef4938544f4bd3a96154d546cd2d32b6053eaef",
    "openings.csv": "1fdadd8f49724e2d15f25bd82c97ed914a2b306044d1e84d307d48707ddc802a",
    "orbits.cpp": "2c52ab9506218f1c701b496c2bf1d2ec89133de54ee4e7f5284301a404d4282a",
    "orbits.csv": "dc2b58f119ba7ea251ac7170c92e21779f66f136721e625da3f5a444970b6535",
    "outcomes.csv": "ba0cde711df305f4f49b9a68515f677b90eccfcc2a1254558c23e976003530d2",
    "pair_cases.csv": "ebf3e7d65e3209454e1858b602c134417cb47d587083137303f7aec60d81d530",
    "pair_compare.csv": "ed580706e5edbcabb79e8cd138d5ab953f434d97f13370d18ad420e4ee8f9b40",
    "pair_counts.csv": "30a5266279f1c24b68f6e45c216588732a541000d4eeeb2bd23ade1dc671fc35",
    "pair_distance.csv": "4fbcf0e77a7b0f9f6f79cce3e6ffe9637abf85ee09e9f8475afe3b6d35a26c70",
    "pair_graph.csv": "067ee29b6f4f0da283660bf1231f140c11ebb5d17d8adb62b68f98e8797cd45d",
    "pair_order.csv": "f83234ca41efbc24303f1df1aadc081b6f14b997bd0ce7540cc89400e64ad73b",
    "remainder.csv": "2d1401f7a49424b63a75e6522513945bdec1193ff98c8369fc4f773710c0397a",
    "replays.csv": "3b67362a3ef6104afaf08252ac16f306344041f37470ed2c526400eff879f304",
    "root_tests.csv": "668e1981f901d732e819f82b8c6fc17447df75539690a5e42ee410f388fe6a9c",
    "screens.csv": "f976aa41b4e1919d12a2517fa8c9791bc9546860c2433aa95a464d582d73b12f",
    "sieve.py": "3a84d713ed6e1716d6085e9b92f8ac8be886d0fcbd8dbd9fdf5bb81bd9474bfa",
    "telltale.py": "af315a8e59ffe4328a218513a63acfe36d6a8f9e9f794d87d2327d4cb59bb335",
    "trace.py": "93c67bc4a0265910f43a0ec23d9333abd7782094417a70da21309e45df7c06cb",
    "wheels.py": "1f7b30feb9f3184665de586c8f8e89402ca339b490675edd2957929f226de602",
    "wheels.svg": "492919fa50caab37566ae6a28b1a6ea41108c9a5adea002991d134305a5989d6"
}


def hashes():
    return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.iterdir() if p.is_file()}


def compare(tables):
    for name, rows in tables.items():
        tmp = io.StringIO(newline="")
        csv.writer(tmp, lineterminator="\n").writerows(rows)
        assert tmp.getvalue().encode() == (HERE / name).read_bytes(),name
    print("Rebuilt",", ".join(sorted(tables)),flush=True)


def data(name):
    with (HERE/name).open() as f:
        yield from csv.DictReader(f)


def quick():
    from telltale import run
    from figure import draw
    from trace import run as trace_all
    from check_holdout import audit
    rows=list(data("layouts.csv"))
    assert len(rows)==4524
    assert all(sum(int(r[k]) for k in ("to_neighbor","to_other","both","waiting"))==48 for r in rows)
    stats = {r["event"]:int(r["count"]) for r in data("pair_counts.csv")}
    assert stats["total"]==sum(int(r["count"]) for r in data("pair_order.csv"))==616848
    assert stats["controlled"]==sum(int(r["count"]) for r in data("pair_compare.csv"))==131353
    assert (stats["silent_chain"],stats["silent_error"])==(140,4)
    assert len(list(data("fan_runs.csv")))==32256
    assert all(int(r["split"])==0 for r in data("fan_twins.csv"))
    assert sum(1 for r in data("candidates.csv"))==2782
    assert sum(1 for r in data("landings.csv"))==5293
    assert sum(1 for r in data("exempt.csv"))==7770
    assert sum(1 for r in data("screens.csv"))==12553
    compare(run())
    compare(trace_all(HERE))
    assert draw(data("motion.csv"))==(HERE/"wheels.svg").read_text()
    audit(HERE)


def full():
    import atlas, first, impact, fan, opening, sieve, holdout
    import check_first, check_impact, check_fan, check_opening, check_holdout
    compare(first.run())
    check_first.audit(HERE)
    compare(impact.run())
    check_impact.audit(HERE)
    compare(fan.run())
    check_fan.audit(HERE)
    with TemporaryDirectory() as tmp:
        for fresh, files in ((False,["orbits.csv","candidates.csv"]),(True,["remainder.csv","fresh.csv"])):
            folder = Path(tmp)/("new" if fresh else "prefix")
            atlas.build(folder,fresh=fresh)
            for name in files:
                assert (folder/name).read_bytes()==(HERE/name).read_bytes(),name
            print("Rebuilt",", ".join(files),flush=True)
    compare(opening.compute(HERE))
    check_opening.audit(HERE)
    compare(sieve.run(HERE))
    compare(holdout.run(HERE))
    check_holdout.check_population(HERE)


def main():
    if sys.argv[1:] not in ([],["--full"]):
        raise SystemExit("Usage: python3.14 -B verify.py [--full]")
    start=hashes()
    for name,digest in EXPECTED.items():
        if start.get(name)!=digest:
            raise SystemExit("Missing or changed file: "+name)
    print("Checked",len(EXPECTED),"study file hashes.",flush=True)
    quick()
    if "--full" in sys.argv:
        full()
    assert start==hashes()
    print("All requested checks passed. Files unchanged.")


if __name__=="__main__":
    main()
