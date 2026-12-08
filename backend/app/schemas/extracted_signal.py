from enum import StrEnum

from pydantic import BaseModel, Field


class SignalType(StrEnum):
    DEMAND_INCREASE = "demand_increase"
    DEMAND_DECREASE = "demand_decrease"
    CAPACITY_EXPANSION = "capacity_expansion"
    CAPACITY_CONSTRAINT = "capacity_constraint"
    INVENTORY_ISSUE = "inventory_issue"
    MARGIN_PRESSURE = "margin_pressure"
    MARGIN_IMPROVEMENT = "margin_improvement"
    CUSTOMER_ORDER_CHANGE = "customer_order_change"
    TECHNOLOGY_TRANSITION = "technology_transition"
    PEER_COMPARISON = "peer_comparison"
    CAPEX_INCREASE = "capex_increase"
    CAPEX_DECREASE = "capex_decrease"
    REVENUE_GROWTH = "revenue_growth"
    REVENUE_DECLINE = "revenue_decline"
    PRICING_POWER = "pricing_power"
    PRICING_PRESSURE = "pricing_pressure"
    SUPPLY_SHORTAGE = "supply_shortage"
    SUPPLY_NORMALIZATION = "supply_normalization"
    UNKNOWN = "unknown"


class Sentiment(StrEnum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"
    MIXED = "mixed"
    UNKNOWN = "unknown"


class ConfidenceLevel(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"


class EvidenceLevel(StrEnum):
    PRIMARY = "primary"
    SECONDARY = "secondary"
    TERTIARY = "tertiary"
    WEAK = "weak"
    UNKNOWN = "unknown"


class EvidenceDirectness(StrEnum):
    DIRECT = "direct"
    INDIRECT = "indirect"
    CONTEXTUAL = "contextual"
    UNCLEAR = "unclear"


class Salience(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"


class TimeHorizon(StrEnum):
    SHORT_TERM = "short_term"
    MEDIUM_TERM = "medium_term"
    LONG_TERM = "long_term"
    UNKNOWN = "unknown"


class ExtractedSignalCreate(BaseModel):
    company: str | None = Field(
        default=None,
        description="Company this signal is about, if clearly identified.",
    )
    supply_chain_node: str | None = Field(
        default=None,
        description="Supply-chain node this signal is about, if clearly identified.",
    )
    # The signal's identity, so it stays required: a signal with no type is not a
    # signal, and there is nothing to record.
    signal_type: SignalType
    summary: str = Field(min_length=1)
    # Annotations about the signal rather than its identity. Each enum carries an
    # unknown member and the prompt tells the model to use it when a field cannot be
    # determined, so an omitted field means the same thing. Defaulted rather than
    # required because requiring them makes one missing annotation discard a whole
    # document's extraction. The tool schema still asks for all of them, so a
    # default is not permission to omit -- see build_extract_signal_tool.
    sentiment: Sentiment = Sentiment.UNKNOWN
    confidence_level: ConfidenceLevel = ConfidenceLevel.UNKNOWN
    evidence_level: EvidenceLevel = EvidenceLevel.UNKNOWN
    evidence_directness: EvidenceDirectness = EvidenceDirectness.UNCLEAR
    salience: Salience = Salience.UNKNOWN
    time_horizon: TimeHorizon = TimeHorizon.UNKNOWN
    evidence_text: str | None = Field(
        default=None,
        description="Short quote or excerpt from the source text supporting the signal.",
    )

class MultiSignalExtractionResult(BaseModel):
    signals: list[ExtractedSignalCreate] = Field(
        default_factory=list,
        description="List of distinct supply-chain signals extracted from one source document.",
    )


class ExtractedSignal(ExtractedSignalCreate):
    """Validated AI extraction output for the Week 1 prototype."""
