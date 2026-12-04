"""Compare the changeover time of two periods."""
from datetime import datetime
from statistics import median

from .split import mins

LOW_N = 3


def _group(results, split, before, after):
    b, a = [], []
    for r in results:
        if split is not None:
            (b if r.event.stop_at < split else a).append(r)
        elif r.event.period == before:
            b.append(r)
        elif r.event.period == after:
            a.append(r)
    return b, a


def _row(key, b, a):
    mb = median([mins(r.times.total) for r in b]) if b else None
    ma = median([mins(r.times.total) for r in a]) if a else None
    delta = change = None
    if mb is not None and ma is not None:
        delta = round(ma - mb, 1)
        change = round(100 * (ma - mb) / mb, 1) if mb else ""
    return {"key": key, "n_before": len(b),
            "median_before": None if mb is None else round(mb, 1),
            "n_after": len(a),
            "median_after": None if ma is None else round(ma, 1),
            "delta_min": delta, "change_%": change,
            "low_n": "low n" if min(len(b), len(a)) < LOW_N else ""}


def compare(results, split=None, before=None, after=None):
    """split is a datetime; otherwise before and after are period labels."""
    b, a = _group(results, split, before, after)
    keys = sorted({r.event.pair for r in b + a})
    rows = [_row(k, [r for r in b if r.event.pair == k],
                 [r for r in a if r.event.pair == k]) for k in keys]
    rows.append(_row("overall", b, a))
    return rows


def parse_split(text):
    return datetime.strptime(text, "%Y-%m-%d")
