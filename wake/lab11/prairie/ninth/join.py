"""Build a longer row from the two complete boundary responses of a shorter one."""


def append_cell(prefix, rule):
    # A block returns its updated value and the side it exited (0 left, 1 right).
    # Repeated arrivals at the interface with the same two values mean a loop.
    def response(x, side):
        head, last = divmod(x, 2)
        in_head = side == 0
        seen = set()
        while (head, last, in_head, side) not in seen:
            seen.add((head, last, in_head, side))
            if in_head:
                result = prefix[head][side]
                if result is None:
                    return None
                head, out = result
                if out == 0:
                    return 2 * head + last, 0
                in_head, side = False, 0
            else:
                last, direction = divmod(rule[2 * last + side], 2)
                if direction == 0:
                    return 2 * head + last, 1
                in_head, side = True, 1
        return None
    return [[response(x, 0), response(x, 1)] for x in range(2 * len(prefix))]


def rows(rule, bound):
    # The empty row transmits either way.
    block = [[(0, 1), (0, 0)]]
    for n in range(1, bound + 1):
        block = append_cell(block, rule)
        yield n, block


def go(table, x, letters):
    result = ''
    for letter in letters:
        x, side = table[x]['AB'.index(letter)]
        result += 'AB'[side]
    return x, result


def rev(x, n):
    return int(format(x, '0' + str(n) + 'b')[::-1], 2)
