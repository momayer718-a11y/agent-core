"""Host adaptation. The fourth author sees one callable and public scheduling terms."""


def schedule(items, prices, protected, venues, k, ask, extend, tour):
    def choose(prices, protected, k):
        if (
            not isinstance(prices, dict)
            or set(prices) != set(items)
            or not all(type(x) is int and x > 0 for x in prices.values())
            or type(protected) is not frozenset
            or not protected.issubset(items)
            or type(k) is not int
            or not 1 <= k <= len(venues)
        ):
            raise ValueError("unsupported planning question")
        return tour(items, dict(prices), protected, venues, k, ask)

    return extend(items, prices, protected, len(venues), k, choose)
