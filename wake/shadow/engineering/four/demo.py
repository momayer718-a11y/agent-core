"""Two complete explanations of one record, then a forced reassignment."""

from pairproof import witness


def examples():
    options = {"first": ["blue", "red"], "next": ["red", "green"], "last": ["blue", "green"]}
    for allowed in (["red"], ["blue"], []):
        yield options, "first", allowed
    yield dict(options, next=["red"]), "first", ["red"]
    yield dict(options, next=["red"]), "first", ["blue"]


if __name__ == "__main__":
    for args in examples():
        print(args, witness(*args))
