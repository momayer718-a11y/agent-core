"""The latch persists. Only unanimous strongest responses can override it."""

from channels import Complete, products


class Peak(Complete):
    def verdict(self, pins):
        peak = max(map(abs, self.strain))
        if not peak:
            return "empty"
        signs = {h*x for h, x in zip(self.strain, products(pins, self.depths), strict=True)
                 if abs(h) == peak}
        if len(signs) > 1:
            return "split"
        return "yes" if peak in signs else "no"

    def cancel(self, pins):
        return self.verdict(pins) == "yes"


class PairPeak(Peak):
    def degrees(self, width):
        return (1, 2)
