"""Read-only replay from the directory containing the study. Standard library only."""
from hashlib import sha256
from pathlib import Path
import re
import sys
from xml.etree import ElementTree

sys.dont_write_bytecode = True
MANIFEST = "SHA256SUMS.txt"


def inventory():
    manifest = Path(MANIFEST)
    if not manifest.is_file() or manifest.is_symlink():
        raise ValueError("missing or unsafe manifest")
    digest = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        value, name = line.split("  ")
        if (not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9]+", name)
                or name in digest or name == MANIFEST):
            raise ValueError("invalid inventory")
        p = Path(name)
        if p.is_symlink() or not p.is_file() or sha256(p.read_bytes()).hexdigest() != value:
            raise ValueError("missing or changed: "+name)
        digest[name] = value
    actual = {p.name for p in Path(".").iterdir() if p.is_file() and not p.name.startswith(".")}
    if len(digest) != 51 or actual != set(digest) | {MANIFEST}:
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
            assert node.tag.split("}")[-1] in {
                "svg", "title", "desc", "g", "text", "circle", "rect", "line", "polygon"}
            assert not any(key.endswith("href") or key.startswith("on") for key in node.attrib)
    return count


def main():
    if not __debug__:
        raise RuntimeError("assertions must be enabled")
    if Path(__file__).resolve().parent != Path.cwd():
        raise RuntimeError("run from the study directory")
    digest = inventory()
    count = links()
    print("Verified", len(digest), "digests and", count, "local links", flush=True)

    import assemble
    import audit
    import contact
    import figures
    import isolation
    import onset
    import probe
    import reach

    seen = set()
    routines = (
        ("isolation", isolation.outputs, 4),
        ("all starts", onset.outputs, 5),
        ("probes", probe.outputs, 3),
        ("one lost edge", contact.outputs, 7),
        ("relaxed support", reach.ideal_output, 1),
        ("physical constructions", assemble.outputs, 2),
        ("one fixed leaf", reach.leaf_output, 3),
        ("figures", figures.outputs, 3),
    )
    for title, generate, size in routines:
        generated = generate()
        assert len(generated) == size and not seen.intersection(generated)
        for name, data in generated.items():
            if data.encode("utf-8") != Path(name).read_bytes():
                raise ValueError("replay differs: "+name)
        seen.update(generated)
        print("Replayed", title, size, flush=True)
    assert seen == {name for name in digest if name.endswith((".csv", ".svg"))}
    assert sum(name.endswith(".csv") for name in seen) == 25
    choices = audit.run()
    assert choices == 1119425 and inventory() == digest
    print("Independent audit matched, including", choices, "legal outgoing choices")
    print("PASS   25 tables   3 figures   5 experiments")


if __name__ == "__main__":
    main()
