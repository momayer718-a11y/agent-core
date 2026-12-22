"""The host allows new prices from the job, never arbitrary outside prices."""


def link(items, prices, protected, venues, k, ask, offers, design, schedule):
    def call(offer):
        if (
            type(offer) is not dict
            or set(offer) != set(items)
            or any(type(p) is not int for p in offer.values())
        ):
            raise ValueError("malformed price inquiry")
        if tuple(offer[name] for name in items) not in offers:
            raise ValueError("unapproved prices")
        value = schedule(items, dict(offer), protected, venues, k, ask)
        if not value["steps"]:
            raise ValueError("initial threshold unreachable")
        return value

    return design(items, offers, call)
