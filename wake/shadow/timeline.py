"""One operation, successive views. Never reuse the old advice."""
from replay import Path, sys, base, sp, python, snapshot
import json

folder = Path(sys.argv[1]).resolve()
folder.mkdir()
history = []
for generation, flags, clock in [(1, ["lag"], 100), (2, [], 100), (2, None, 105),
                                 (3, ["revoked"], 105), (3, None, 106)]:
    if flags is not None:
        sp.run(python + [base / "service.py", folder, str(generation), *flags], check=True)
    before = snapshot(folder)
    advice = sp.check_output(python + [base / "check.py", folder, str(clock)], text=True).strip()
    assert snapshot(folder) == before
    history.append(dict(generation=generation, now=clock, publication=flags, advice=advice))
print(json.dumps(history, indent=2))
