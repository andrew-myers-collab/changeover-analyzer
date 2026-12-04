"""Small builders for the tests."""
import os
import tempfile
from datetime import datetime

from changeover.model import Data, Event, Step
from changeover.rules import DEFAULTS

SAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "samples")
EVENTS = os.path.join(SAMPLES, "events.csv")
STEPS = os.path.join(SAMPLES, "steps.csv")
BAD_STEPS = os.path.join(SAMPLES, "bad_steps.csv")

EV_HEADER = "event_id,line,from_product,to_product,stop_at,first_good_at,period\n"
ST_HEADER = "event_id,step_id,step_name,category,start,end,movable\n"


def dt(text):
    """Time on 2026-03-02 like '08:00', or a full date-time."""
    if "T" not in text:
        text = "2026-03-02T" + text
    return datetime.fromisoformat(text)


def ev(eid="E1", stop="08:00", good="08:40", pair=("DEMO-A", "DEMO-B"), period="", line="LINE-1"):
    return Event(eid, line, pair[0], pair[1], dt(stop), dt(good), period)


def st(sid, cat, start, end, movable="", eid="E1"):
    return Step(eid, sid, "step " + sid, cat, dt(start), dt(end), movable)


def worked():
    """The worked example of the spec."""
    return ev(), [st("S1", "prepare", "07:50", "08:10"), st("S2", "remove", "08:10", "08:20"),
                  st("S3", "mount", "08:20", "08:30"), st("S4", "trial", "08:32", "08:40")]


def data_of(*pairs):
    d = Data()
    for e, steps in pairs:
        d.events.append(e)
        d.steps.extend(steps)
    return d


def rules(**kw):
    r = dict(DEFAULTS)
    r.update(kw)
    return r


class TempFiles:
    """Mixin that writes text files into a temporary folder."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)

    def write(self, name, text):
        path = os.path.join(self._tmp.name, name)
        with open(path, "w", newline="", encoding="utf-8") as f:
            f.write(text)
        return path
