"""At a trusted data owner, admit a finite expression and run it on a message bag."""

from collections import defaultdict

from .channel import compile_feature
from .plan import BITS


def eligible(t, flags):
    deadline = min(at for k, at in t[1] if k == "C") + 10
    return tuple(
        x for (k, at), x in zip(t[1], flags, strict=True) if k == "A" and at <= deadline
    )


def admit(expr):
    nodes = 0

    def account(depth):
        nonlocal nodes
        nodes += 1
        if nodes > 4096 or depth > 96:
            raise ValueError("program quota")

    def visit(node, depth):
        account(depth)
        if type(node) is bool:
            return lambda xs: node
        if type(node) is not tuple or not node or type(node[0]) is not str:
            raise ValueError("malformed program")
        op = node[0]
        if op == "atleast" and len(node) == 3:
            _, k, selector = node
            if type(k) is not int or not 1 <= k <= 12 or selector is None:
                raise ValueError("invalid test")
            fn = compile_feature(selector)
            # Count each occurrence, including subtrees shared in memory.
            stack = [(selector, depth + 1)]
            while stack:
                part, d = stack.pop()
                account(d)
                if type(part) is tuple:
                    stack.extend((child, d + 1) for child in part[1:])
            accepted = frozenset(x for x in BITS if fn(x))
            return lambda xs: sum(x in accepted for x in xs) >= k
        if op == "not" and len(node) == 2:
            sub = visit(node[1], depth + 1)
            return lambda xs: not sub(xs)
        if op in ("and", "or") and len(node) == 3:
            left = visit(node[1], depth + 1)
            right = visit(node[2], depth + 1)
            if op == "and":
                return lambda xs: left(xs) and right(xs)
            return lambda xs: left(xs) or right(xs)
        raise ValueError("unsupported program")

    if expr is None:
        return lambda xs: None, 0
    fn = visit(expr, 1)
    return fn, nodes


def order_floor(rows, labels):
    grouped = defaultdict(lambda: [0, 0])
    for (ticket, flags), y in zip(rows, labels, strict=True):
        grouped[ticket, tuple(sorted(eligible(ticket, flags)))][y] += 1
    return sum(min(counts) for counts in grouped.values())
