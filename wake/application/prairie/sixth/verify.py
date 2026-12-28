"""Offline read-only audit of the sealed data. No generator imports."""
from hashlib import sha256
from pathlib import Path
from check_two import audit_two
from check_many import audit_many
from check_edge import audit_edge
from check_grip import audit_grip
from check_order import audit_order


def main():
    if not __debug__:
        raise SystemExit("assertions must be enabled")
    for name, expected in SEALED.items():
        assert sha256(Path(name).read_bytes()).hexdigest() == expected, name
    audit_two()
    audit_many()
    audit_edge()
    audit_grip()
    audit_order()
    print("OK: original errors preserved. Independent results match.")


SEALED = {
    "edge.jsonl": "311265fd422cf18ace09fbba07ae31940cf99d30de486fd12546a76d0e1a9f1b",
    "first.jsonl": "b2d7948cacedf36329b0e8513482ebeb240a8839ad254dbe9395c94a6fc1e828",
    "grip.jsonl": "547e0e6732cd90ef00ecd9795b97dbf4644b61f46cf48a6a905ed49403863a17",
    "many.jsonl": "eb097a9b3ceb00d3f2a8cf883f07faa3c3d0c68114104eaf9ad5b9cb0223e959",
    "order.jsonl": "819fe8af7cb5fa272a5baac9ba459378d2074c7f539a3e8747adfd4107a46328",
    "paired.jsonl": "6193b6f358a1869f9c7659071c659af6997423ca2432cde95380fc890bf5a5d0",
    "single.jsonl": "4a3e9937ad0cd07300165f1cea24fd6a7d69bdba0d0c02331a259167aaf64c69",
    "two.jsonl": "e1e93e0edcf9958d3199cda46e9ed0a462905d340f9ba527ae0321d0736676ad",
}


if __name__ == "__main__":
    main()
