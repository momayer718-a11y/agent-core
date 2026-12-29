"""Change only the travel time from the cam to the driven feeder."""
from settle import summarize


def format_orders(raw):
    # Fixed groups of four keep the daily orders easy to count.
    header,*rows = raw.splitlines()
    result = [header]
    for line in rows:
        parts = line.split(',')
        w = parts[5]
        assert all(x in '0123' for x in w)
        parts[5] = ' '.join(w[i:i+4] for i in range(0,len(w),4))
        result.append(','.join(parts))
    return '\n'.join(result)+'\n'


def run():
    inputs = [((c,k,d),(c,k,d)) for c in range(1,7) for k in sorted((3,2*c))
              for d in range(21)]
    data = summarize(inputs,'C,K,d','lag')
    data['lag_reversals.csv'] = format_orders(data['lag_reversals.csv'])
    return data


if __name__=='__main__':
    print(run()['lag.csv'])
