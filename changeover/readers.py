"""Read the two CSV files and report CO001 to CO004."""
import csv
import os
import re
from datetime import datetime

from .model import Data, Event, Finding, Step

_DT = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d)?$")
EVENT_REQUIRED = ["event_id", "line", "from_product", "to_product",
                  "stop_at", "first_good_at"]
STEP_REQUIRED = ["event_id", "step_id", "step_name", "category", "start", "end"]


def parse_dt(text):
    """Parse YYYY-MM-DDTHH:MM[:SS]. Raise ValueError for any other form."""
    t = (text or "").strip()
    if not _DT.match(t):
        raise ValueError(f"bad date-time '{t}'")
    return datetime.strptime(t, "%Y-%m-%dT%H:%M:%S" if len(t) == 19 else "%Y-%m-%dT%H:%M")


def _read(path, required, findings):
    """Return (line_number, row) pairs. Add CO001 for a missing file or column."""
    name = os.path.basename(str(path))
    try:
        f = open(path, newline="", encoding="utf-8-sig")
    except OSError:
        findings.append(Finding("CO001", "", "", f"cannot open file '{name}'"))
        return []
    with f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        missing = [c for c in required if c not in header]
        if missing:
            findings.append(Finding("CO001", "", "",
                                    f"'{name}' misses column {', '.join(missing)}"))
            return []
        return list(enumerate(reader, start=2))


def _get(row, key):
    return (row.get(key) or "").strip()


def load(events_path, steps_path):
    """Read both files. Rows with an error are left out and get a finding."""
    data = Data()
    f = data.findings
    known = set()          # every event_id seen, also the ones left out
    seen = set()
    valid = set()          # events that are kept
    for n, row in _read(events_path, EVENT_REQUIRED, f):
        eid = _get(row, "event_id")
        if not eid:
            f.append(Finding("CO001", "", "", f"events line {n}: empty event_id"))
            continue
        if eid in seen:
            f.append(Finding("CO002", eid, "", "duplicate event_id"))
            continue
        seen.add(eid)
        known.add(eid)
        try:
            stop = parse_dt(_get(row, "stop_at"))
            good = parse_dt(_get(row, "first_good_at"))
        except ValueError as e:
            f.append(Finding("CO001", eid, "", str(e)))
            continue
        if good <= stop:
            f.append(Finding("CO003", eid, "", "first_good_at is not after stop_at"))
            continue
        valid.add(eid)
        data.events.append(Event(eid, _get(row, "line"), _get(row, "from_product"),
                                 _get(row, "to_product"), stop, good,
                                 _get(row, "period")))
    seen_steps = set()
    for n, row in _read(steps_path, STEP_REQUIRED, f):
        eid, sid = _get(row, "event_id"), _get(row, "step_id")
        if not eid or not sid:
            f.append(Finding("CO001", eid, sid, f"steps line {n}: empty event_id or step_id"))
            continue
        if eid not in known:
            f.append(Finding("CO004", eid, sid, "step names an unknown event"))
            continue
        if (eid, sid) in seen_steps:
            f.append(Finding("CO002", eid, sid, "duplicate step_id in this event"))
            continue
        seen_steps.add((eid, sid))
        try:
            start = parse_dt(_get(row, "start"))
            end = parse_dt(_get(row, "end"))
        except ValueError as e:
            f.append(Finding("CO001", eid, sid, str(e)))
            continue
        if end < start:
            f.append(Finding("CO003", eid, sid, "step end is before start"))
            continue
        movable = _get(row, "movable").lower()
        if movable not in ("", "yes", "no"):
            f.append(Finding("CO001", eid, sid, f"bad movable value '{movable}'"))
            continue
        if eid not in valid:
            continue       # event was left out for its own error
        data.steps.append(Step(eid, sid, _get(row, "step_name"),
                               _get(row, "category").lower(), start, end, movable))
    return data
