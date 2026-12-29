"""
VitalSign Entity
Represents a single vital-sign measurement for a patient.

Key methods
-----------
is_within_normal_range()  -> bool
trend(history)            -> float  # slope per minute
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
_NORMAL_RANGES: dict[str, Tuple[float, float]] = {
    "BP": (90, 120),  # systolic, the upper number
    "HR": (60, 100),
    "Temp": (36, 38),
    "SpO2": (95, 100),
}
_NORMAL_DIASTOLIC = (60, 80)  # the lower blood-pressure number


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
    type: str  # 'BP', 'HR', 'SpO2', ...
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
