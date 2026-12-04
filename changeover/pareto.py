"""Pareto list of the loss per product pair or per category."""
from statistics import median

from .split import mins, step_split


def pareto(results, by="pair"):
    groups = {}
    if by == "pair":
        for r in results:
            groups.setdefault(r.event.pair, []).append(mins(r.times.total))
    else:
        for r in results:
            per_cat = {}
            for s in r.steps:
                internal, _ = step_split(s, r.event)
                per_cat[s.cat] = per_cat.get(s.cat, 0.0) + internal
            for cat, sec in per_cat.items():
                if sec > 0:
                    groups.setdefault(cat, []).append(mins(sec))
    items = sorted(((sum(v), k, v) for k, v in groups.items()),
                   key=lambda t: (-t[0], t[1]))
    grand = sum(t[0] for t in items)
    rows, running = [], 0.0
    for loss, key, vals in items:
        running += loss
        rows.append({"key": key, "events": len(vals), "loss_min": round(loss, 1),
                     "mean_min": round(loss / len(vals), 1),
                     "median_min": round(median(vals), 1),
                     "share_%": round(100 * loss / grand, 1) if grand else 0.0,
                     "cum_%": round(100 * running / grand, 1) if grand else 0.0})
    return rows
