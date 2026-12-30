"""Run python3.14 -B verify.py in a copy containing only this study."""

from hashlib import sha256
import os
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parent
LIST = "SHA256SUMS.txt"
sys.dont_write_bytecode = True


def inventory():
    state = {}
    for path in sorted(ROOT.iterdir()):
        if path.is_symlink() or not path.is_file():
            raise ValueError("unexpected entry " + path.name)
        stat = path.stat()
        state[path.name] = (sha256(path.read_bytes()).hexdigest(), stat.st_mode,
                            stat.st_size, stat.st_mtime_ns)
    lines = "".join(meta[0] + "  " + name + "\n" for name, meta in state.items() if name != LIST)
    if LIST not in state or (ROOT / LIST).read_bytes() != lines.encode("ascii"):
        raise ValueError("manifest mismatch")
    return state


def validate(outputs, checked):
    for name, value in outputs.items():
        if name in checked or Path(name).read_bytes() != value:
            raise ValueError("data mismatch " + name)
        checked.add(name)


def main_panel(label, checked):
    import audit_panels
    import press
    import revision
    import run_panel
    import score

    words, added = (press.development(), ()) if label == "dev" else (revision.words(), revision.ADDED)
    raw = run_panel.run(words, label, added)
    validate(raw, checked)
    validate(score.evaluate(raw, label, added), checked)
    del raw
    print(label, "replayed and scored byte for byte", flush=True)
    audit_panels.check(label)


def carts(checked):
    import audit_cart
    import cartshop
    import marker_score
    import witness

    observations = cartshop.run()
    validate(observations, checked)
    validate(marker_score.evaluate(observations), checked)
    validate(witness.examples(observations), checked)
    del observations
    print("cart trials and opposing witnesses reconstructed", flush=True)
    audit_cart.check()


def main():
    os.chdir(ROOT)
    original = inventory()
    print("manifest verified", len(original), "files including manifest", flush=True)
    import audit_motion
    import audit_pairs
    import audit_unseen
    import records
    import revision
    import rollup
    import unseen

    suite = unittest.defaultTestLoader.loadTestsFromNames(["test_unseen", "protocol_checks"])
    result = unittest.TextTestRunner().run(suite)
    if not result.wasSuccessful() or result.testsRun != 20 or result.skipped:
        raise ValueError("incomplete or failed tests")
    audit_unseen.check(unseen.openings)
    checked = set()
    fitted = records.training()
    validate(fitted, checked)
    revision.pressure(records.read(fitted["old.csv"]))
    audit_motion.check_training()
    for label in ("dev", "hold"):
        main_panel(label, checked)
    validate(rollup.aggregate(), checked)
    rollup.verify()
    validate(audit_pairs.pair_results(), checked)
    carts(checked)
    audit_pairs.check_markers()
    if checked != {f for f in original if f.endswith((".csv", ".json"))}:
        raise ValueError("not all evidence checked")
    if inventory() != original:
        raise ValueError("source changed")
    print("PASS", len(checked), "data files rebuilt, all audits match, inputs unchanged")


if __name__ == "__main__":
    main()
