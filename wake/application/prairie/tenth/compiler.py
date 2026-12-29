"""Count complete local starts modulo k. Each command holds one ready tick."""
def compile_ordered(x):
    k, m = len(x), sum(x)
    if k == 1 or not m:
        return ()
    peak = x.index(max(x))
    commands = [peak]*m
    for j in range(1, k):
        i = (peak+j) % k
        commands.extend([i]*x[i])
    return tuple(commands)
