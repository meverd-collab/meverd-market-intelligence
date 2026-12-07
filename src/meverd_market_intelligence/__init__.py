"""MEVERD Market Intelligence: evidence-first, read-only core."""

from .models import EvidenceType, MarketObservation, Price, Quality, RecordType, Source
from .normalize import normalize_observation, normalize_title
from .quality import assess_observation
from .matching import compare_product_pair, match_across_sources

__all__ = [
    "EvidenceType",
    "MarketObservation",
    "Price",
    "Quality",
    "RecordType",
    "Source",
    "assess_observation",
    "compare_product_pair",
    "match_across_sources",
    "normalize_observation",
    "normalize_title",
]

__version__ = "0.1.0"
