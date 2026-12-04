"""Rules file, data checks CO005 to CO007, and candidate rules CO010 to CO014."""
import json
from dataclasses import dataclass
from datetime import timedelta

from .model import CATEGORIES, Finding
from .split import event_times, mins, step_split

DEFAULTS = {"external_categories": ["prepare", "transport"],
            "adjust_share_pct": 40, "gap_warn_min": 2.0, "window_pad_h": 4}


def load_rules(path=None):
    """Return (rules, findings). Keys that the file leaves out keep the default."""
    rules, findings = dict(DEFAULTS), []
    if path is None:
        return rules, findings
    try:
        with open(path, encoding="utf-8-sig") as f:
            raw = json.load(f)
        if not isinstance(raw, dict):
            raise ValueError("top level must be an object")
        for key, default in DEFAULTS.items():
            if key not in raw:
                continue
            v = raw[key]
            if key == "external_categories":
                ok = isinstance(v, list) and all(isinstance(x, str) for x in v)
            else:
                ok = isinstance(v, (int, float)) and not isinstance(v, bool)
            if not ok:
                raise ValueError(f"bad value for {key}")
            rules[key] = [x.lower() for x in v] if key == "external_categories" else v
    except (OSError, ValueError) as e:
        findings.append(Finding("CO001", "", "", f"cannot use rules file: {e}"))
    return rules, findings


@dataclass
class Candidate:
    step: object
    rule_id: str
    internal_min: float


@dataclass
class Result:
    event: object
    steps: list
    times: object
    candidates: list
    movable: float      # minutes
    projected: float    # minutes


def _candidates(event, steps, rules):
    out = []
    for s in steps:
        internal, _ = step_split(s, event)
        if internal <= 0:
            continue
        if s.cat in rules["external_categories"] and s.movable != "no":
            out.append(Candidate(s, "CO010", mins(internal)))
        elif s.movable == "yes":
            out.append(Candidate(s, "CO011", mins(internal)))
    return out


def analyze(data, rules):
    """Return one Result per event, in file order."""
    by_event = {}
    for s in data.steps:
        by_event.setdefault(s.event_id, []).append(s)
    results = []
    for e in data.events:
        steps = by_event.get(e.event_id, [])
        t = event_times(e, steps)
        cands = _candidates(e, steps, rules)
        movable = sum((c.internal_min for c in cands), 0.0)
        results.append(Result(e, steps, t, cands, movable,
                              max(0.0, mins(t.total) - movable)))
    return results


def data_findings(data, rules):
    """CO005, CO006, CO007."""
    out = []
    pad = timedelta(hours=rules["window_pad_h"])
    counts = {}
    for s in data.steps:
        counts[s.event_id] = counts.get(s.event_id, 0) + 1
    for e in data.events:
        if not counts.get(e.event_id):
            out.append(Finding("CO005", e.event_id, "", "event has no steps"))
    ev = {e.event_id: e for e in data.events}
    for s in data.steps:
        e = ev[s.event_id]
        if s.end <= e.stop_at - pad or s.start >= e.first_good_at + pad:
            out.append(Finding("CO006", s.event_id, s.step_id,
                               "step is far outside the changeover window"))
        if s.category not in CATEGORIES:
            out.append(Finding("CO007", s.event_id, s.step_id,
                               f"unknown category '{s.category}', used as other"))
    return out


def rule_findings(results, rules):
    """CO010 to CO014."""
    out = []
    for r in results:
        eid = r.event.event_id
        for c in r.candidates:
            msg = "move outside the stop" if c.rule_id == "CO010" else \
                "step is marked movable"
            out.append(Finding(c.rule_id, eid, c.step.step_id, msg))
        adj = 0.0
        for s in r.steps:
            internal, _ = step_split(s, r.event)
            if internal > 0 and s.cat == "wait":
                out.append(Finding("CO012", eid, s.step_id, "waiting inside the stop"))
            if s.cat in ("adjust", "trial"):
                adj += internal
        if adj * 100 > rules["adjust_share_pct"] * r.times.total:
            out.append(Finding("CO013", eid, "", "adjustment loss high"))
        if mins(r.times.unassigned) > rules["gap_warn_min"]:
            out.append(Finding("CO014", eid, "",
                               f"unassigned time {mins(r.times.unassigned):.1f} min"))
    return out


def sort_findings(findings):
    return sorted(findings, key=lambda f: (f.event_id, f.step_id, f.id))
