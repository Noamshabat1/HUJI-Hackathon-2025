"""
VitalSign Entity
Represents a single vital-sign measurement for a patient.

Key methods
-----------
is_within_normal_range()  -> bool
is_critical()             -> bool
moved_away_since(earlier) -> float
trend(history)            -> float  # slope per minute
full_name()               -> str
display()                 -> str
to_dict()                 -> dict
"""

from __future__ import annotations
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import List, Optional, Tuple

# ------------------------------------------------------------
# Helpers
# ------------------------------------------------------------
VITAL_NAMES: dict[str, str] = {
    "BP": "Blood pressure",
    "HR": "Heart rate",
    "RR": "Breathing rate",
    "SpO2": "Oxygen (SpO2)",
    "Temp": "Temperature",
}

# What counts as normal for an adult in hospital, both ends included.
#   NEWS2: the early warning score of the Royal College of Physicians
#   BTS: the British Thoracic Society oxygen guideline
#   AHA: the American Heart Association
_NORMAL_RANGES: dict[str, Tuple[float, float]] = {
    "BP": (101, 139),  # systolic, the upper number. NEWS2 scores 100 as low, 140 is high blood pressure
    "HR": (51, 100),  # NEWS2 scores 50 as slow, AHA calls more than 100 fast
    "RR": (12, 20),  # NEWS2 scores less than 12 as slow and more than 20 as fast
    "Temp": (36, 38),  # NEWS2 scores more than 38 as fever
    "SpO2": (94, 100),  # the BTS target for most patients starts at 94
}
_NORMAL_DIASTOLIC = (60, 89)  # the lower number. Below 90/60 is low, 140/90 is high

# One reading like this needs a doctor now: the values that score 3 in NEWS2
_CRITICAL_LIMITS: dict[str, Tuple[float, float]] = {
    "BP": (90, 220),
    "HR": (40, 131),
    "RR": (8, 25),
    "Temp": (35, float("inf")),
    "SpO2": (91, float("inf")),
}


def normal_ranges() -> dict[str, dict[str, float]]:
    """The same ranges for the screens, so they can't disagree with the alerts."""
    ranges = {kind: {"low": low, "high": high} for kind, (low, high) in _NORMAL_RANGES.items()}
    lower_low, lower_high = _NORMAL_DIASTOLIC
    ranges["BP"].update(lower_low=lower_low, lower_high=lower_high)
    return ranges


def _distance_outside(value: float, bounds: Tuple[float, float]) -> float:
    low, high = bounds
    return max(low - value, value - high, 0)


def _parse_iso(ts: str) -> datetime:
    """Fast ISO-8601 parser (YYYY-MM-DDTHH:MM:SS)."""
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


# ------------------------------------------------------------
# Main dataclass
# ------------------------------------------------------------
@dataclass
class VitalSign:
    timestamp: str  # ISO-8601 (stored as string for easy JSON)
    type: str  # 'BP', 'HR', 'RR', 'SpO2', ...
    value: float
    unit: str
    diastolic: Optional[float] = None  # only for BP

    # ------------------------------------------------------------------
    # Business logic
    # ------------------------------------------------------------------
    def is_within_normal_range(self) -> bool:
        """
        True  -> reading within clinical reference range
        False -> outside range (could be low or high)
        If the vital type is unknown, we conservatively return True so the
        rest of the pipeline doesn’t raise.
        """
        return self.distance_from_normal() == 0

    def distance_from_normal(self) -> float:
        """How far the reading is outside its normal range. 0 means normal."""
        bounds = _NORMAL_RANGES.get(self.type)
        if bounds is None:
            return 0
        distance = _distance_outside(self.value, bounds)
        if self.diastolic is not None:
            distance = max(distance, _distance_outside(self.diastolic, _NORMAL_DIASTOLIC))
        return distance

    def is_critical(self) -> bool:
        """True when this reading alone needs urgent attention."""
        if self.type not in _CRITICAL_LIMITS:
            return False
        low, high = _CRITICAL_LIMITS[self.type]
        return self.value <= low or self.value >= high

    def moved_away_since(self, earlier: "VitalSign") -> float:
        """How far an abnormal reading moved the wrong way: up if it is high, down if it is low."""
        low, high = _NORMAL_RANGES.get(self.type, (self.value, self.value))
        if self.value > high:
            return self.value - earlier.value
        if self.value < low:
            return earlier.value - self.value
        return 0

    def full_name(self) -> str:
        return VITAL_NAMES.get(self.type, self.type)

    def display(self) -> str:
        """The reading the way staff write it, like '130/85 mmHg'."""
        number = f"{self.value:g}"
        if self.diastolic is not None:
            number += f"/{self.diastolic:g}"
        return f"{number}{'' if self.unit == '%' else ' '}{self.unit}"

    def trend(self, history: List["VitalSign"]) -> float:
        """
        Rough slope (Δvalue / Δminutes) over recent *history* of the **same**
        vital-sign type. A positive slope means values are trending up.

        Parameters
        ----------
        history : List[VitalSign]
            MUST contain the *older* records of the same `type`.
            (self is assumed to be the newest measurement.)

        Returns
        -------
        slope_per_min : float
            NaN if there is fewer than 2 points or mismatched types.
        """
        # Filter only the same type
        series = [v for v in history if v.type == self.type] + [self]
        if len(series) < 2:
            return float("nan")

        # Sort by timestamp
        series.sort(key=lambda v: v.taken_at())

        # Compute simple linear regression slope (Ordinary Least Squares)
        # over time in minutes.
        t0 = _parse_iso(series[0].timestamp)
        xs, ys = [], []
        for v in series:
            delta_min = (_parse_iso(v.timestamp) - t0).total_seconds() / 60.0
            xs.append(delta_min)
            ys.append(v.value)

        n = len(xs)
        mean_x = sum(xs) / n
        mean_y = sum(ys) / n
        ss_xy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
        ss_xx = sum((x - mean_x) ** 2 for x in xs)

        if ss_xx == 0:
            return 0.0
        slope = ss_xy / ss_xx  # units: value change per minute
        return slope

    # ------------------------------------------------------------------
    # Convenience
    # ------------------------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "name": self.type,
            "value": self.value,
            "diastolic": self.diastolic,
            "unit": self.unit,
            "timestamp": self.timestamp
        }

    def taken_at(self) -> datetime:
        """When the reading was taken. A time with no zone counts as UTC."""
        taken = _parse_iso(self.timestamp)
        return taken if taken.tzinfo else taken.replace(tzinfo=timezone.utc)

    # Nice repr for debugging
    def __repr__(self) -> str:  # noqa: D401
        return f"<VitalSign {self.type}={self.value} @ {self.timestamp}>"
