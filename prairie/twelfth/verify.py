"""Read-only verification of the central studies. --full regenerates all tables."""
import hashlib
import sys
from pathlib import Path
from collections import Counter

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
SEALED={
    "CRITERION.md": "0b7876da5b1edb993a479c48b02b1a4c53f9c5760cde44039ef6007cd40b6851",
    "CROSS.md": "e26854d3b8dc260307238c20b7f9239b4fba0574ffad14ba300ff042c4d54bb1",
    "PIVOT.md": "2b0260b1c21f721a9be8e79e32afd437b72200377d00d2604b94f3d081a9fd47",
    "PLAN.md": "8d6e7f5f2b656c1e7e9816bb0dfb52827fe2fb291f5f2715fdd2cb955e2f8286",
    "RETURN.md": "3b428da79f9a6919c7ffd92d0a8669f7e283a63f72a117c08360ee33d23f5e5c",
    "TEST.md": "71c89755b7ffb8fca7d17036889b463baf7e65288e8e42a672e157b9c718c8e2",
    "TRIAL.md": "cd3f6c13408e8e6d9abb72fe5057870406e895c2c2a338b8d381f12b4abbfee1",
    "again.cpp": "38171e03810a3d82df33fd5c27de09a1533f275c00a52ae27d1f8bc9a9269019",
    "again.py": "09f17c994fb62a3499b46e8248373cff5dba0de6f630ac32e9c6dc41e8115199",
    "arrival.hpp": "023e841c7fffd206ba68ea01ca2bb12a9f79944c31120b238105c49ed3336e4e",
    "audit_feed.py": "d2e0910871c7bd6b098d9b7bcecd1d86f869392e9d723e1a160d8e0a37f34cde",
    "bench.hpp": "419da7362743250a38dd7074b8c4e58df2765af79fc04155822454e2b751496f",
    "blind.py": "8bd97a5722626570720701610a3239ab9ce19cce1bdd0cbcdff29d13a73ae36f",
    "cart.cpp": "fe85f5bdc6b4cdf17ecc081b7a3a3f343a9be39c65676b52c917437953d0cebf",
    "cart.csv": "e15225d62f756ffeba788ebc37d08000aa66c5e8b0dccb982c9b2d6b84a52900",
    "cart.py": "c52febf5e8299e17419b27fd74baf3a6135e9febe47064d6403ff5560805d7de",
    "change.cpp": "08ad0d8a4d1e1835742d41d955671ddaa2f2811832610b2ada8c4b0d65dabb10",
    "change.csv": "ad6d00fd87db82a626908fe76e9acc9e946bc52d529b93a63b11b7f071d6b546",
    "change.py": "f4c3fdadc8853d11d508bff2d09a884e2cf3775fa3301aeff273edcdf75afdf6",
    "common.csv": "d14a3f646d7dc60557e4866fe775b5db9e6dad8c0935a363be22ed038e3f4653",
    "curves.csv": "7e354c3cecaabb3d639cae2078892632ddf6ec4da8363de125518277c99d6b74",
    "cycles.csv": "39fdd9007798e204ab3922148133138bce185c853c770f2c3d1d76c93b894f7f",
    "early.csv": "666af9fd9b10d30dde42ba93b06bf1fbf91e0a5f16897cf6c654bedc1c9b6c31",
    "extend.csv": "eb3fb6a1c6168009e8c256fcc3a4f7d46a6860f8524759f92c92fcb9bab27c52",
    "extra.csv": "45c2582770d485823f3032f76e85ea5f50cff593b5b4ce011688d892bf936a03",
    "feed.csv": "64aa3e484ba795f3e2128718988fb4a89402380209231e29d529555b07fbac31",
    "feed.py": "d4ef35c27ff0126dc7be6068d4b7578e6f36ec423145c5c5c68119c04e4297a5",
    "first.csv": "2bdbed2dc131898771016737a4a1308f2ed07e92ac0ba94149d5b30993d6a86a",
    "history.hpp": "a1f7dc8955b98eb98029e3ec4e1f7f3ad2b81e01a1ed94a53afee31b02682c9a",
    "leaders.csv": "cce5b007e2e42eb615c8972b66ec68653f5a01cf67b820f5c3b7ca1bf6bc715d",
    "load.csv": "ba8a5794e739d8fe38fdcdb5612565cf79be6811eb6e564b405a2a43dea6dcff",
    "long_eleven.csv": "f44ffbe3235fd9f2eeea0aeb2b121769998966a12cd7e6a33e72fccd55041cc0",
    "long_small.csv": "05d878dc387822da7b05fe98854ae3de820288dabfc8978b5fe8ef99c5b0cf78",
    "motion.csv": "3bfaed0b913284fa2e274a893e1d86bcf93d208c478a9057246c4fa8184e86df",
    "needs.csv": "db1a0d381237101254b3c23c5b863784b65eb0f29b7b3bac1e3d2979cc2976dd",
    "offsets.csv": "e6eaa715d00341f6ae1912e5662d2ac51b48a0838ebeab7af55f7bab28a21a8a",
    "pair.cpp": "b517afca6385ba1d13b2ae6464e13432424f5b5d35299e87a52e868a3f703072",
    "pair.py": "8cc51019215e73bd322e9b2d7106b454db8d7c53348d303ed0abb7e3f225c946",
    "pairs.csv": "f67cf1e0b0f6c13e62b7a59c296e133ae2045f571ec453294a513b61edabd407",
    "presses.csv": "e41c3e0e10bb49439ee96f470119cfbeb8cadb111d9c919b299ab8fa5dfd4166",
    "replay.py": "9621902d661dc61661c2e5ddb17742c2a62bddc6abc66c725ef118b08cab3256",
    "rounds.csv": "4a6c1f0ac7fadd4ececf88f81461eb2bf6b1dc00b76e327c98190e076c03a2f1",
    "runner.py": "25308e3e705e0876aedf18fd60328bde6ac8a9599c25e03f73fccab6b7c406b0",
    "shapes.csv": "7a75e113ba313ece7081bd74b83df3f8a6b7b0b06e7f4808931912c72f8479b9",
    "short_eleven.csv": "86bc172cd332828331f35b717fc4a976a3f323b8276c0ca28aabcdbc934681e3",
    "short_small.csv": "f7930e0178cb6f921cb8658ac440710bf4d21384f67b9da7ea616d94da4750f6",
    "split_eleven.csv": "1f544b838d60d8a84b0512bbbaf8f3b0d85d45e8fc86d7d6a950b81e923ac523",
    "split_small.csv": "7c0be6e5c3a2c1fbffefd7780e9a85b8245ba967f49f009e3b4b32cb3e03e563",
    "starts.csv": "9bbfe405655f126c54854a5fbc589d820b9cffd1070c22bd340a8cde8b4f6c42",
    "stress.csv": "65c3e86bb07aed6ed3b0815e75d1e29f4f0ae7e922dc7cb33af902fd9253ec48",
    "tables.py": "abb2184b84148059c3bdef9c436b4b624a9a44f44a83c09d427ddd5349a146ee",
    "tracks.csv": "e80a6171795dbc4ca5c933b245a62312842048128d953aa58f32ef22ece9d63a",
    "twin.cpp": "b3e243559645b6390210a76a7514edbead2f30638b68d790af002f3cfd389746",
    "twin.py": "b0f91a22d81ea8623b5ae49ea0dc762c97c031d9317d6cd84d5a24eb80b66792",
    "twins.csv": "9df1bcdc0e7e73cbe4ba3fe8acfb99fc639e640846a91a73a3932a8c77bbd231",
    "twopath.csv": "d5e5177f256a93a971ecc385a0905b16ef2e479118183e22855d5a36fcae0fbf",
    "wires.csv": "19ab6df71dff2ebe9a07a2c55dd80b7d73cadefdcf02ad5c4106ab493a1021c1",
    "wires.py": "dc7f7a97c70fdcd02c168189834ef59a2e9fbcf1c7a2ff3e8093a1ab2515ca8b",
    "witness.csv": "217e3a4db16b3ea7dfd507d36291fb82d29b9044be214ff4b49f3cd59bb07344"
}


def snapshot():
    return {f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in HERE.iterdir() if f.is_file()}


def totals(rows,fields):
    a=Counter()
    for row in rows:
        for k in fields.split():a[k]+=int(row[k])
    return tuple(a[k] for k in fields.split())


def compare():
    from tables import read
    for layout in ("near_in","far_in"):
        assert totals((r for r in read("feed") if r["layout"]==layout),
                      "preblocked follower independent both neither")== (75456,3550,8449,848795,10238)
    assert totals(read("cart"),"eligible follower independent rest single_f single_i unknown")==(
        1008798,10563,17441,980794,641,331,0)
    assert totals(read("change"),"count phases pending")== (1008798,820517,1624)
    assert len(read("extra"))==1624 and all(r["side"]==r["mirror"]=="1" for r in read("extra"))
    assert totals(read("offsets"),"period mirror phase wrong mixed unknown")==(
        212500,59369,16896,106037,30198,0)
    tracks=read("tracks")
    key=lambda r:tuple(r[k] for k in "n word a cap h".split())
    modes={}
    for m,live,uniform,loose,strict in [
            ("0",43849,3945,1563,628),("-1",39635,3522,0,0),("1",41408,3671,0,0)]:
        cases=[r for r in read("load") if r["mode"]==m]
        assert totals(cases,"uniform live fixed mixed unknown common_unknown")==(
            uniform,live,0,111444-live,0,0)
        by={key(r):int(r["rank"]) for r in tracks if r["mode"]==m}
        assert (len(by),sum(v<=2 for v in by.values()),sum(v==1 for v in by.values()))==(
            uniform,loose,strict)
        modes[m]=by
    shared=set.intersection(*(set(s) for s in modes.values()))
    assert len(shared)==3204 and Counter(modes["0"][k] for k in shared)=={1:296,2:901,3:2007}
    print("Headline totals and common geometry counts agree.",flush=True)


def run():
    if not __debug__ or sys.argv[1:] not in ([],["--full"]):
        raise SystemExit("Use python3.14 -B verify.py with assertions. Optional --full.")
    full=bool(sys.argv[1:])
    before=snapshot()
    for name,digest in SEALED.items():
        if before.get(name)!=digest:
            raise ValueError("Missing or changed file: "+name)
    assert {f for f in before if f.endswith((".csv",".cpp",".hpp",".py"))
            and f not in ("verify.py","check.py")}<=set(SEALED)
    print(len(SEALED),"sealed files checked. Full regeneration:",full,flush=True)
    import replay,blind
    compare()
    blind.check()
    replay.run(full)
    if full:
        import feed,wires,audit_feed,cart,change,again,twin,pair
        feed.run()
        audit_feed.check()
        wires.run()
        cart.run()
        change.run()
        again.run()
        twin.run()
        pair.run()
    assert snapshot()==before
    print("All requested checks passed. Files unchanged.")


if __name__=="__main__":
    run()
