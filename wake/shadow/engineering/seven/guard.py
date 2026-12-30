"""Keep all consistent projections within a declared two-contact bound."""

from functools import lru_cache

from memory import Worker, short_rules


@lru_cache(maxsize=32768)
def extended(width, fast, slow):
    smallest = short_rules(width, fast, slow)
    # Any superset of a separating projection also separates.
    return tuple(mask for mask in range(1 << width)
                 if mask.bit_count() <= 2 and any(mask & base == base for base in smallest))


class Guard(Worker):
    def rules(self):
        if self.arm == "B":
            return extended(self.width, self.fast, self.slow)
        return super().rules()
