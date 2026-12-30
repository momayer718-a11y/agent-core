"""Two nested decision tests on the same local observations."""

from respond import with_receipt


def cautious_test(position, change):
    return (position != 0 and change > 0) or (position == 0 and change < 0)


def relaxed_test(position, change):
    return cautious_test(position, change) or (position > 1 and change < 0)


cautious = with_receipt(cautious_test)
relaxed = with_receipt(relaxed_test)
