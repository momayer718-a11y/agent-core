"""Exact, offline verifier for a globally shared stock of resources."""

from itertools import product


def _mapping(value, label):
    if not isinstance(value, dict) or any(not isinstance(k, str) for k in value):
        raise ValueError(f"{label} must be a dictionary with string keys")
    return value


def _validate(doc):
    _mapping(doc, "document")
    stock = _mapping(doc.get("stock"), "stock")
    orders = _mapping(doc.get("orders"), "orders")
    if any(type(v) is not int or v < 0 for v in stock.values()):
        raise ValueError("stock must contain nonnegative integers")
    for order_id, order in orders.items():
        modes = _mapping(_mapping(order, order_id).get("modes"), "modes")
        for name, mode in modes.items():
            _mapping(mode, name)
            if type(mode.get("points")) is not int:
                raise ValueError(f"invalid points for {order_id}/{name}")
            for resource, qty in _mapping(mode.get("use"), "use").items():
                if resource not in stock or type(qty) is not int or qty < 0:
                    raise ValueError(f"invalid {resource} usage for {order_id}/{name}")
    links = doc.get("links", [])
    if not isinstance(links, (list, tuple)):
        raise ValueError("links must be a sequence")  # noqa: TRY004 - public contract
    for link in links:
        if not isinstance(link, (tuple, list)) or len(link) != 3:
            raise ValueError("expected a link with two endpoints and a score")
        x, y, delta = link
        if not all(isinstance(v, str) and v in orders for v in (x, y)) or x == y:
            raise ValueError("invalid link endpoints")
        if type(delta) is not int:
            raise ValueError("invalid link score")
    return stock, orders, links


def evaluate(doc: dict, plan: dict) -> int:
    """Reject an invalid plan or document. Each listed link applies once."""
    stock, orders, links = _validate(doc)
    _mapping(plan, "plan")
    left = stock.copy()
    score = 0
    for key, name in plan.items():
        if (
            key not in orders
            or not isinstance(name, str)
            or name not in orders[key]["modes"]
        ):
            raise ValueError(f"unknown order or mode for {key}")
        mode = orders[key]["modes"][name]
        score += mode["points"]
        for resource, qty in mode["use"].items():
            left[resource] -= qty
            if left[resource] < 0:
                raise ValueError(f"insufficient {resource}")
    return score + sum(delta for x, y, delta in links if x in plan and y in plan)


def _groups(stock, orders, links):
    """Collect options locally only when link dependencies are fully internal."""
    neighbors = {k: [] for k in orders}
    for x, y, _ in links:
        neighbors[x].append(y)
        neighbors[y].append(x)
    seen = set()
    for root in orders:
        if root in seen:
            continue
        component = [root]
        seen.add(root)
        for key in component:
            for other in neighbors[key]:
                if other not in seen:
                    component.append(other)
                    seen.add(other)
        edges = [edge for edge in links if edge[0] in component]
        alternatives = [(None, *orders[key]["modes"]) for key in component]
        choices = {}
        for names in product(*alternatives):
            selected = {k: v for k, v in zip(component, names) if v is not None}
            modes = [orders[k]["modes"][v] for k, v in selected.items()]
            usage = tuple(sum(m["use"].get(r, 0) for m in modes) for r in stock)
            if any(n > limit for n, limit in zip(usage, stock.values())):
                continue
            gain = sum(m["points"] for m in modes)
            for x, y, delta in edges:
                if x in selected and y in selected:
                    gain += delta
            if usage not in choices or gain > choices[usage][0]:
                choices[usage] = gain, selected
        # Skipping the whole component always gives zero and consumes nothing.
        options = [
            (gain, sum(u), u, p)
            for u, (gain, p) in choices.items()
            if gain > 0 or not any(u)
        ]
        yield sorted(options, key=lambda item: item[0], reverse=True)


def best(doc: dict) -> tuple[int, dict]:
    """Return a global optimum. Links forming pairs keep local enumeration small."""
    stock, orders, links = _validate(doc)
    groups = sorted(_groups(stock, orders, links), key=lambda g: g[0][0], reverse=True)
    capacity = tuple(stock.values())
    total = sum(capacity)
    # Pooling resources drops constraints. Rounding each pooled cost down
    # bounds table size and preserves an upper bound on every feasible suffix.
    unit = 1 + total // 512
    budget = total // unit
    upper = [[0] * (budget + 1) for _ in range(len(groups) + 1)]
    for i in reversed(range(len(groups))):
        for gain, cost, _, _ in groups[i]:
            weight = cost // unit
            for b in range(weight, budget + 1):
                upper[i][b] = max(upper[i][b], gain + upper[i + 1][b - weight])

    winner = 0, {}
    prefix = [{} for _ in groups]
    path = []

    def search(i, left, pooled, score):
        nonlocal winner
        if score + upper[i][pooled // unit] <= winner[0]:
            return
        if i == len(groups):
            winner = score, {k: v for part in path for k, v in part.items()}
            return
        # No link crosses a component boundary. Equal stock at this depth
        # gives equal continuation choices, so only the best prefix matters.
        if prefix[i].get(left, -1) >= score:
            return
        prefix[i][left] = score
        for gain, cost, usage, selected in groups[i]:
            remaining = pooled - cost
            if (
                remaining < 0
                or score + gain + upper[i + 1][remaining // unit] <= winner[0]
            ):
                continue
            after = tuple(a - b for a, b in zip(left, usage))
            if after and min(after) < 0:
                continue
            path.append(selected)
            search(i + 1, after, remaining, score + gain)
            path.pop()

    search(0, capacity, total, 0)
    return winner
