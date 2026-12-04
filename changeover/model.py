"""Data classes shared by all modules."""
from dataclasses import dataclass, field
from datetime import datetime

CATEGORIES = ("prepare", "transport", "remove", "mount", "adjust",
              "trial", "clean", "inspect", "wait", "other")

SEVERITY = {
    "CO001": "error", "CO002": "error", "CO003": "error", "CO004": "error",
    "CO005": "warning", "CO006": "warning", "CO007": "warning",
    "CO010": "info", "CO011": "info", "CO012": "warning",
    "CO013": "info", "CO014": "warning",
}


@dataclass(frozen=True)
class Event:
    event_id: str
    line: str
    from_product: str
    to_product: str
    stop_at: datetime
    first_good_at: datetime
    period: str = ""

    @property
    def pair(self):
        return f"{self.from_product}>{self.to_product}"


@dataclass(frozen=True)
class Step:
    event_id: str
    step_id: str
    step_name: str
    category: str
    start: datetime
    end: datetime
    movable: str = ""

    @property
    def cat(self):
        """Category used in the maths. An unknown category counts as other."""
        return self.category if self.category in CATEGORIES else "other"


@dataclass(frozen=True)
class Finding:
    id: str
    event_id: str
    step_id: str
    message: str

    @property
    def severity(self):
        return SEVERITY[self.id]

    def as_dict(self):
        return {"id": self.id, "severity": self.severity,
                "event_id": self.event_id, "step_id": self.step_id,
                "message": self.message}


@dataclass
class Data:
    events: list = field(default_factory=list)
    steps: list = field(default_factory=list)
    findings: list = field(default_factory=list)
