"""
SocialProfile Entity
Captures social determinants relevant to discharge planning.

Key methods
-----------
is_socially_ready()          -> bool
needs_social_work_referral() -> bool
to_dict()                    -> dict
"""

from __future__ import annotations
from dataclasses import dataclass, asdict, field
from typing import List


# ---------------------------------------------------------------------------
# Main dataclass
# ---------------------------------------------------------------------------
@dataclass
class SocialProfile:
    living_situation: str  # 'alone', 'family', 'institution'
    caregiver_available: bool
    home_address: str
    support_contacts: List[str] = field(default_factory=list)

    # ----------------------------------------------------------------------
    # Business logic
    # ----------------------------------------------------------------------
    def is_socially_ready(self) -> bool:
        """
        Discharge-ready from a *social* standpoint if:
        • the patient has a usable address, AND
        • a caregiver is available OR they do not live alone.
        """
        has_address = bool(self.home_address.strip())
        has_support = self.caregiver_available or self.living_situation != "alone"
        return has_address and has_support

    def needs_social_work_referral(self) -> bool:
        """True when social discharge criteria are **not** met."""
        return not self.is_socially_ready()

    # ----------------------------------------------------------------------
    # Convenience
    # ----------------------------------------------------------------------
    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def default() -> "SocialProfile":
        """Return a neutral profile (used when a patient has none)."""
        return SocialProfile(
            living_situation="unknown",
            caregiver_available=False,
            home_address="",
        )

    # nicer repr for debugging
    def __repr__(self) -> str:  # noqa: D401
        status = "ready" if self.is_socially_ready() else "needs-referral"
        return f"<SocialProfile {status} ({self.living_situation})>"
