"""Post-development deductions. No outcome is used to change a controller."""

from collections import Counter, defaultdict
import csv
from io import StringIO

from survey import csv_bytes, table


def rows(data, name):
    return csv.DictReader(StringIO(data[name].decode("ascii")))


def examine(data, length):
    proof = defaultdict(Counter)
    signs = defaultdict(Counter)
    span = defaultdict(Counter)
    report = []
    for bcode in range(2**length):
        b = format(bcode, "0"+str(length)+"b")
        day = {}
        for event in rows(data, "fixed_"+b+".csv"):
            route = event["route"]
            c, d = event["c"], event["d"]
            h, when = int(event["h"]), int(event["n"])
            key = c, d, h, route, when
            complement = all(u != v for u, v in zip(b, c))
            changed = int(event["nowC"]) != 0
            lasting = bool(int(event["actions"]) & 2)
            now = int(event["nowA"]) < 0 and int(event["nowB"]) <= 0
            price_c = int(event["loopC"])
            price_d = int(event["loopD"])
            expected = complement and changed
            odd = (3*c.count("1")+length) % 2 == 1
            for subset in (("all", "suitable") if now else ("all",)):
                proof[route, subset].update(n=1, change_C=changed, complementary=complement,
                                             persist_C=lasting, rule_errors=lasting != expected,
                                             odd_and_persist=lasting and odd,
                                             odd_errors=lasting and odd and price_c != 0,
                                             C_up=price_c > 0, C_down=price_c < 0,
                                             D_up=price_d > 0, D_down=price_d < 0,
                                             D_up_C_merged=price_d > 0 and not lasting,
                                             zero_C_with_different_actions=lasting and price_c == 0)
            day[key] = now, lasting, price_c, price_d, int(event["actions"])
        for x, y in zip(rows(data, "x_"+b+".csv"), rows(data, "y_"+b+".csv"), strict=True):
            if x["route"] != "C1":
                continue
            case = x["case"]
            _, c, d, shift, phase = case.split("_")
            h = int(phase)
            k = bytes.fromhex(x["K"])
            votes = bytes.fromhex(y["XK"])
            for n, vote in enumerate(votes, 6+10*length):
                if n % 5 == h:
                    continue
                # Reconstruct past short intervals from the local ready sequence.
                at = [16*i+6-int(i % 5 == h) for i in range(n)]
                intervals = [v-u for u, v in zip(at, at[1:])]
                witness = next((i for i in range(4, n)
                                if intervals[i-1] < sorted(intervals[i-4:i-1])[1]
                                and k[i] & 112 == 64), None)
                certified = witness is not None
                now, active, dc, dd, actions = day[c, d, h, "C1", n]
                for group in (("all", "X_good") if now and vote & 1 else ("all",)):
                    signs["C1", group].update(n=1, evidence=certified, synced=not active,
                                             missed=not certified and not active,
                                             false_clear=certified and active,
                                             D_action=certified and bool(actions & 1),
                                             D_up=certified and dd > 0,
                                             D_down=certified and dd < 0)
                    if certified and dd > 0 and not any(row[0] == group for row in report):
                        report.append([group, case, n, witness, dc, dd])
        for pulse in rows(data, "single_"+b+".csv"):
            span[pulse["route"], pulse["model"], int(pulse["merge"])].update(n=1)
    for pulse in rows(data, "z_pulses.csv"):
        span[pulse["route"], "Z", int(pulse["merge"])].update(n=1)
    return {"law.csv": table(proof, ["route", "subset"]),
            "certificate.csv": table(signs, ["route", "subset"]),
            "residual.csv": csv_bytes([["group", "case", "decision", "evidence",
                                       "cycle_C", "cycle_D"], *report]),
            "duration.csv": table(span, ["route", "model", "merge"])}
