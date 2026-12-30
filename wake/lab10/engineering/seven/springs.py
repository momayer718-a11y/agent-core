"""Two ways of using the same two displacements. No downstream input."""

from linebook import produce


def energy(u, v):
    return int(u*u+v*v <= 2)


def short_bar(u, v):
    return int(u+v <= 1)


def rescore(standard, held=False):
    """Require byte identity of every shared arm before reusing a table."""
    batch = "hold" if held else "dev"
    output = {}
    for version, linkage in (("spring", energy), ("short", short_bar)):
        stem = batch+"_"+version
        tables = produce(held, linkage, stem)
        for tag in ("settings", "gear", "fast", "fresh", "blank"):
            if tables.pop(stem+"_"+tag+".csv") != standard[batch+"_"+tag+".csv"]:
                raise ValueError("shared reference differs "+tag)
        output.update(tables)
    return output


def holdout():
    standard = produce(True, prefix="hold")
    return standard | rescore(standard, True)
