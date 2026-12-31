"""
MonitorRecording Entity
What the bedside monitor stored for one patient: heart rate, breathing and
oxygen once a minute, and every blood pressure the cuff took.

It is only for the chart. Alerts and answers go by the readings staff recorded,
because a monitor also stores coughs, movement and loose sensors.

In the file each vital sign is one line of text, so people can still read the
file. A dash is a minute with no reading:
    "HR": "93 95 - 94"            one number a minute
    "BP": "9:129/75 68:131/72"    minute:upper/lower
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Dict

EVERY_MINUTE = ("HR", "RR", "SpO2")


@dataclass
class MonitorRecording:
    start: str  # ISO-8601, the time of minute 0
    lines: Dict[str, str]

    def to_record(self) -> Dict[str, str]:
        return {"start": self.start, **self.lines}

    def to_dict(self) -> Dict[str, Any]:
        """The same with real numbers, for the chart."""
        answer: Dict[str, Any] = {"start": self.start, "BP": []}
        for kind in EVERY_MINUTE:
            answer[kind] = [None if v == "-" else int(v) for v in self.lines.get(kind, "").split()]
        for reading in self.lines.get("BP", "").split():
            minute, numbers = reading.split(":")
            upper, lower = numbers.split("/")
            answer["BP"].append({"minute": int(minute), "value": int(upper), "diastolic": int(lower)})
        return answer

    @staticmethod
    def from_record(record: Dict[str, str]) -> MonitorRecording:
        lines = {kind: line for kind, line in record.items() if kind != "start"}
        return MonitorRecording(start=record["start"], lines=lines)
