"""Read one JSON request per line. After 'read', send true or false to authorize release."""
import hashlib
import json
import sys


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def require(ok):
    if not ok:
        raise ValueError("invalid evidence")


def natural(x):
    return type(x) is int and x >= 0


def validate_scope(scope):
    require(type(scope) is list and len(scope) == 3)
    require(type(scope[0]) is str and scope[0] and all(map(natural, scope[1:])))


def project(sheet, scope, width):
    require(sheet.keys() == {"scope", "complete", "pages"})
    validate_scope(sheet["scope"])
    require(sheet["scope"] == scope and type(sheet["complete"]) is bool)
    require(type(sheet["pages"]) is list)
    prev, rows = -1, []
    for index, page in sheet["pages"]:
        require(natural(index) and index > prev)
        require(type(page) is list and 0 < len(page) <= width)
        prev = index
        for row in page:
            require(type(row) is list and len(row) == 3)
            pos, op, result = row
            require(natural(pos) and (pos - 1) // width == index)
            require(type(op) is str and op and natural(result))
            require(not rows or pos > rows[-1][0])
            rows.append(row)
    return rows


def coverage(rows, scope, fence):
    if fence is None:
        return "unknown:no-fence"
    require(fence.keys() == {"scope", "first", "last", "through", "digest"})
    validate_scope(fence["scope"])
    require(fence["scope"] == scope)
    require(all(natural(fence[k]) for k in ("first", "last", "through")))
    require(fence["first"] == 1)
    if fence["through"] < scope[2]:
        return "unknown:watermark"
    if len(rows) > fence["last"] or (rows and rows[-1][0] > fence["last"]):
        return "unknown:range"
    if len(rows) != fence["last"] or any(row[0] != i for i, row in enumerate(rows, 1)):
        return "unknown:gap"
    content = json.dumps([scope, rows], separators=(",", ":")).encode()
    if hashlib.sha256(content).hexdigest() != fence["digest"]:
        return "unknown:digest"
    return None


def decide(request):
    method = request["method"]
    channels = {"single": ["A"], "claim": ["A"], "echo": ["A", "copy"],
                "pair": ["A", "B"], "b_claim": ["B"], "a_bound": ["A"],
                "bound": ["B"]}[method]
    bounded = method in ("a_bound", "bound")
    allowed = {"method", "allow", "query", *channels}
    if "B" in channels:
        allowed.add("link")
    if bounded:
        allowed.add("F")
    require(request.keys() <= allowed)
    scope, op, expected, width = request["query"]
    validate_scope(scope)
    require(type(op) is str and op and natural(expected) and natural(width) and width > 0)
    hits = []
    for name in channels:
        if name not in request:
            return "unknown:no-source"
        if name == "B" and request.get("link") != "tap":
            return "unknown:dependent"
        sheet = request[name]
        rows = project(sheet, scope, width)
        if bounded:
            reason = coverage(rows, scope, request.get("F"))
            if reason:
                return reason
        elif method != "single" and not sheet["complete"]:
            return "unknown:unclaimed"
        hits.append([r for r in rows if r[1] == op])
    if len(hits) == 2 and hits[0] != hits[1]:
        return "unknown:disagree"
    if not hits[0]:
        return "deny:zero" if bounded else "unknown:empty"
    if len(hits[0]) > 1:
        return "deny:repeat"
    if hits[0][0][2] != expected:
        return "deny:mismatch"
    return "use:once" if bounded else "use:visible"


def inspect(line, stream):
    try:
        req = json.loads(line, object_pairs_hook=unique)
        if req["allow"] is not True:
            return "unknown:permission"
        answer = decide(req)
        print("read", flush=True)
        if stream.readline().strip() != "true":
            return "unknown:revoked"
        return answer
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError):
        return "unknown:invalid"


def guard(event, args):
    # Fail the child on unexpected I/O after imports. This is not an OS sandbox.
    if event == "open" or event.startswith(("os.", "socket.", "subprocess.", "shutil.")):
        raise RuntimeError("unexpected I/O")


if __name__ == "__main__":
    sys.addaudithook(guard)
    for line in sys.stdin:
        print(inspect(line, sys.stdin), flush=True)
