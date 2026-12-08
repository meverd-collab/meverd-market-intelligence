"""MEVERD Market Intelligence: evidence-first, read-only core."""

from .models import EvidenceType, MarketObservation, Price, Quality, RecordType, Source
from .normalize import normalize_observation, normalize_title
from .quality import assess_observation
from .matching import compare_product_pair, match_across_sources
from .sku_identity import compare_sku_identity, extract_sku_identity
from .price_normalization import compare_normalized_prices, normalize_comparable_price
from .observation_history import build_observation_history, classify_presence
from .observation_store import SQLiteObservationStore
from .opportunity_signals import evaluate_opportunity, rank_opportunities
from .opportunity_pipeline import build_opportunity_review_report

__all__ = [
    "EvidenceType", "MarketObservation", "Price", "Quality", "RecordType", "Source",
    "assess_observation", "compare_product_pair", "match_across_sources",
    "compare_sku_identity", "extract_sku_identity", "normalize_comparable_price",
    "compare_normalized_prices", "build_observation_history", "classify_presence", "SQLiteObservationStore",
    "evaluate_opportunity", "rank_opportunities", "build_opportunity_review_report",
    "normalize_observation", "normalize_title",
]

__version__ = "0.1.0"
