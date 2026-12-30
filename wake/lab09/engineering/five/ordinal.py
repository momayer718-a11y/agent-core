"""A second local decision rule. Its only statistic is a rank within own costs."""


def decide(arrival, completed):
    history = [finish-start for start, finish in completed if finish <= arrival]
    if not history:
        return 0
    latest = history[-1]
    return int(len({x for x in history if x < latest}) >= 2)
