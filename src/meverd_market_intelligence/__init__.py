"""MEVERD Market Intelligence: evidence-first, read-only core."""

from .models import EvidenceType, MarketObservation, Price, Quality, RecordType, Source
from .normalize import normalize_observation, normalize_title
from .quality import assess_observation

__all__ = [
    "EvidenceType",
    "MarketObservation",
    "Price",
    "Quality",
    "RecordType",
    "Source",
    "assess_observation",
    "normalize_observation",
    "normalize_title",
]

__version__ = "0.1.0"
