"""Interval maths. All results are in seconds; use mins() for output."""
from dataclasses import dataclass


def mins(seconds):
    return seconds / 60


def _clip(start, end, event):
    """Clip [start, end) to the stop window. Return None when empty."""
    a, b = max(start, event.stop_at), min(end, event.first_good_at)
    return (a, b) if b > a else None


def step_split(step, event):
    """Return (internal, external) seconds of one step."""
    length = (step.end - step.start).total_seconds()
    clipped = _clip(step.start, step.end, event)
    internal = (clipped[1] - clipped[0]).total_seconds() if clipped else 0.0
    return internal, length - internal


def covered_seconds(steps, event):
    """Length of the union of the step intervals inside the stop window."""
    spans = sorted(c for c in (_clip(s.start, s.end, event) for s in steps) if c)
    total, cur_end = 0.0, None
    for a, b in spans:
        if cur_end is None or a > cur_end:
            total += (b - a).total_seconds()
            cur_end = b
        elif b > cur_end:
            total += (b - cur_end).total_seconds()
            cur_end = b
    return total


@dataclass(frozen=True)
class EventTimes:
    total: float        # C
    internal: float     # sum over steps; can exceed covered
    external: float
    covered: float      # union of the steps inside the window
    unassigned: float
    overlap: float      # internal - covered


def event_times(event, steps):
    total = (event.first_good_at - event.stop_at).total_seconds()
    internal = external = 0.0
    for s in steps:
        i, e = step_split(s, event)
        internal += i
        external += e
    covered = covered_seconds(steps, event)
    return EventTimes(total, internal, external, covered,
                      max(0.0, total - covered), internal - covered)
