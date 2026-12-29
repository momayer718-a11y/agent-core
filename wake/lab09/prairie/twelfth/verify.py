"""Read-only, standard-library verification. Invoke with python3.14 -B verify.py."""
from hashlib import sha256
from pathlib import Path
import re
import sys
from xml.etree import ElementTree


def inventory():
    digest = {}
    for line in Path("SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        value, name = line.split("  ")
        if not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9]+", name) or name in digest:
            raise ValueError("invalid inventory")
        p = Path(name)
        if p.is_symlink() or not p.is_file() or sha256(p.read_bytes()).hexdigest() != value:
            raise ValueError("missing or changed: " + name)
        digest[name] = value
    actual = {p.name for p in Path(".").iterdir() if p.is_file() and not p.name.startswith(".")}
    if actual != set(digest) | {"SHA256SUMS.txt"}:
        raise ValueError("unexpected inventory")
    return digest


def links():
    count = 0
    for page in sorted(Path(".").glob("*.md")):
        for target in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
            assert Path(target).name == target and Path(target).is_file(), (page, target)
            count += 1
    for svg in Path(".").glob("*.svg"):
        root = ElementTree.parse(svg).getroot()
        assert root.tag.endswith("}svg")
        for node in root.iter():
            assert node.tag.split("}")[-1] in {"svg", "title", "desc", "g", "text",
                                               "circle", "rect", "line"}
            assert not any(key.endswith("href") for key in node.attrib)
    return count


def main():
    if not __debug__:
        raise RuntimeError("assertions required")
    if Path.cwd().resolve() != Path(__file__).resolve().parent:
        raise RuntimeError("run from the study directory")
    sys.dont_write_bytecode = True
    digest = inventory()
    n_links = links()
    print("inventory", len(digest), "links", n_links, flush=True)
    import single
    import local
    import paths
    import lengths
    import clocks
    import writers
    import solo_local
    import sectors
    import solo_sample
    import independent
    import figures

    matched = set()
    for module in (single, local, paths, lengths, clocks, writers, solo_local, sectors,
                   solo_sample, figures):
        for name, text in module.outputs().items():
            assert name not in matched and Path(name).read_bytes() == text.encode("utf-8"), name
            matched.add(name)
        print("matched", module.__name__, flush=True)
    assert matched == {name for name in digest if name.endswith((".csv", ".svg"))}
    count = independent.run()
    assert digest == inventory()
    print("PASS", sum(f.endswith(".csv") for f in matched), "tables,",
          sum(f.endswith(".svg") for f in matched), "figures,", count, "independent replays")


if __name__ == "__main__":
    main()
