"""Post hoc: alternate probes at observed openings and conditional optimality."""
from replay import check_file, csv_text, require, seed, step, visit_data


def alternatives(visits):
    table = []
    for row in visits:
        if row['arm'] == 'cut' or row['g'] == 1:
            continue
        k = 'G' if row['a1'] == 'F' else 'F'
        force = 3 if k == row['plus'] else -3
        other = step(6, row['q0'], 0, force)[0]
        reset = step(6, seed(row['source']), 0, force)[0]
        table.append(dict(slot=row['slot'], q0=row['q0'], seed=seed(row['source']),
                          alternative=k, p1_keep=other, p1_cut=reset))
    return table


def choices():
    table = []
    for q in range(13):
        for force in (-3, 3):
            p1, q1, n = step(6, q, 0, force)
            repeat = step(p1, q1, n, force)[0]
            switch = step(p1, q1, n, -force)[0]
            require((p1 > 6) == (force > 0) and p1 != 6, 'ambiguous probe')
            require((repeat > switch) == (p1 > 6) and repeat != switch, 'sign rule fails')
            table.append(dict(q0=q, force=force, p1=p1, q1=q1, repeat=repeat,
                              switch=switch, gap=abs(repeat-switch)))
    return table


def diagnostic():
    visits, _ = visit_data()
    table = alternatives(visits)
    tests = choices()
    return dict(alternative_changes=[r['slot'] for r in table if r['p1_keep'] != r['p1_cut']],
                cases=len(tests), minimum_gap=min(r['gap'] for r in tests),
                maximum_gap=max(r['gap'] for r in tests))


def verify_diagnostic():
    visits, _ = visit_data()
    check_file('alternatives.csv', csv_text(alternatives(visits)))
    check_file('choices.csv', csv_text(choices()))
    print('diagnostic', diagnostic())


if __name__ == '__main__':
    verify_diagnostic()
