"""Third experiment. Fresh fixed-source trials with three passive cart readings."""

from hashlib import sha256
from itertools import product
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, TemporaryFile

import press
from records import table
from revision import EXTERNAL_LIMIT
from run_panel import exchange, store

DEVICES = ("plain", "middle", "dial")
SIZE = 384


def inputs():
    for shape in product(".huv", repeat=7):
        yield "".join(shape)
    for i in range(7):
        for shape in product(".huv", repeat=6):
            yield "".join((*shape[:i], "f", *shape[i:]))


def make(row, word):
    normal = press.build(word)
    removed = [press.build(word, line) for line in "XY"]
    data = dict(row=row, word=word)
    for source in "XY":
        actual = press.dispatch(source, normal)
        data[source.lower()] = press.encode(actual)
        impact = [0] * 7
        for weight, experiment in zip((1, 2), removed):
            for i, result in enumerate(press.dispatch(source, experiment)):
                if result != actual[i]:
                    impact[i] += weight
        data["effect_" + source.lower()] = "".join(map(str, impact))
    return data


def instrument(pattern, device):
    count = rotor = 0
    for j in range(3):
        if pattern[j] == "1":
            count += 1
            rotor = (rotor + j) % 3
    value = {"plain": 0, "middle": int(pattern[1]), "dial": rotor}[device]
    return format(3*count + value, "x")


def pack(item):
    data = dict(row=item["row"], requests="".join(str(int(q != ".")) for q in item["word"]))
    for q in "xy":
        output = press.calendar(item[q], 7)
        data[q] = output
        data["tags_" + q] = "".join(instrument(output[j:j+3], d)
                                    for j in (0, 3) for d in DEVICES)
    return data


def trial(batch, source, names, device, child):
    if exchange(child, "N" + str(len(batch))) != "ok":
        raise ValueError("reset")
    with TemporaryFile(mode="w+b", buffering=0) as stream:
        for t in range(7):
            action = exchange(child, "P")
            if len(action) != len(batch) or set(action) - set("abAB.!"):
                raise ValueError("pre")
            store(stream, "P" + action)
            q = "Q" + "".join(a["requests"][t] for a in batch)
            store(stream, q)
            if exchange(child, q) != "ok":
                raise ValueError("job")
            if t in (2, 5):
                pos = t - 2 + DEVICES.index(device)
                packet = "".join(a[source][t] + a["tags_" + names[0]][pos] +
                                 a["tags_" + names[1]][pos] for a in batch)
            else:
                packet = "".join(a[source][t] + "--" for a in batch)
            store(stream, "R" + packet)
            if exchange(child, "R" + packet) != "ok":
                raise ValueError("cart")
        stream.seek(0)
        raw = stream.read()
    seqs = [line[1:] for line in raw.decode("ascii").splitlines()[::3]]
    return (["".join(digits) for digits in zip(*seqs, strict=True)],
            dict(device=device, source=source, names=names, start=batch[0]["row"],
                 size=len(batch), digest=sha256(raw).hexdigest()))


def run():
    works = [make(i, word) for i, word in enumerate(inputs())]
    packets = [pack(a) for a in works]
    results = {"marker_work.csv": table(works), "marker_packets.csv": table(packets)}
    logs = []
    choices = {}
    for device in DEVICES:
        with TemporaryDirectory() as empty:
            program = Path("reader.py")
            (Path(empty) / program.name).write_bytes(program.read_bytes())
            with subprocess.Popen([sys.executable, "-B", "-I", "-S", program.name], cwd=empty,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="ascii",
                                  text=True) as child:
                child.stdin.write(device + " " + str(EXTERNAL_LIMIT) + "\n")
                for source, names in product("xy", press.NAMES):
                    selections = []
                    for i in range(0, len(works), SIZE):
                        decisions, receipt = trial(packets[i:i+SIZE], source, names, device, child)
                        selections.extend(decisions)
                        logs.append(receipt)
                    choices[device, source, names] = selections
                child.stdin.close()
                if child.stdout.read() or child.wait():
                    raise ValueError("observer exit")
    for source, names in product("xy", press.NAMES):
        results[f"marker_{source}_{names}.csv"] = table(
            dict(row=j, **{d: choices[d, source, names][j] for d in DEVICES})
            for j in range(len(works)))
    results["marker_log.csv"] = table(logs)
    return results
