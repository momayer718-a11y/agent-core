"""Independent schedules for the two-wire boundary. Called by verify on existing graphs."""


def explain(row, graph, require):
    n, roles = row['n'], row['roles']
    c, w = roles.index('C'), roles.index('W')
    dark = '0'*n
    walk = [dark]

    def advance(i, until):
        for _ in range(12):
            x = walk[-1]
            if x[i] == until:
                return
            choices = [v for v in graph[x] if v[i] != x[i]]
            require(len(choices) == 1, (row, walk, i, until))
            walk.append(choices[0])
        raise ValueError((row, walk))

    # Mark withdrawal before light, or the wrong observation order.
    if 'G' in row['bridges'] or 'LF' in row['post']:
        for i in range(n):
            advance(i, 'u')
        if 'G' in row['bridges']:
            i = row['bridges'].index('G')
            advance(i, 'g')
            advance(1-i, 'y')
        else:
            i = row['post'].index('LF')
            advance(1-i, 'y')
            advance(i, 't')
            advance(1-i, '1')
            advance(i, 'y')
        for phase in '1-0':
            for i in range(n):
                advance(i, phase)
        require(walk[-1] == dark and row['longest'] == -1, row)
        return

    if len(row['pre']) == 1:
        if row['pre'] == 'F':
            walk[0] = '0'*w+'1'+'0'*(n-w-1)
        else:
            advance(w, '+')
        origin = walk[-1]
        advance(c, 'c')
        advance(c, '0')
        require(walk[-1] == origin and row['longest'] == -1, row)
        return

    if row['pre'] == 'FL':
        # W is already lit. Leave C at the second pre-read, fill the rest greedily.
        walk[0] = '0'*w+'1'+'0'*(n-w-1)
        advance(c, 'b')
        for i in range(2, n):
            if walk[-1][i-1] != '1' and walk[-1][(i+1) % n] != '1':
                advance(i, '1')
        for i in range(2, n):
            if walk[-1][i] == '0' and walk[-1][i-1] != '1':
                advance(i, 'a')
        require(not graph[walk[-1]] and row['bad'] > 0 and row['longest'] >= 0, row)
        return

    require(row['longest'] >= 0 and row['bad'] == row['mobile'] == 0, row)
    if n == 3 and roles == 'CW':
        # Silent-looking lamps are not a completion certificate.
        trace = '000 00a 00u a0u b0u u0u +0u t0u y0u s0u 10u 101'.split()
        require(all(y in graph[x] for x, y in zip(trace, trace[1:])), trace)
