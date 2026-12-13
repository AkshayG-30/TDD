"""Pydantic schemas for the Temporal Knowledge Drift Detection pipeline.

v0.3: Added temporal event extraction, knowledge drift analysis,
predictive risk, verification intervals, reference date reasoning,
formal freshness model, what-changed explanations, and evaluation models.
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from enum import Enum

from pydantic import BaseModel, Field


# ──────────────────────────────────────────────
# Enums
# ──────────────────────────────────────────────

class TemporalSensitivityLevel(str, Enum):
    STATIC = "STATIC"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class VerificationStatus(str, Enum):
    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    UNCERTAIN = "UNCERTAIN"
    POTENTIALLY_OUTDATED = "POTENTIALLY_OUTDATED"
    UNVERIFIED = "UNVERIFIED"


class TemporalRisk(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class TemporalStatus(str, Enum):
    """Explicit temporal status for verified claims."""
    CURRENTLY_TRUE = "CURRENTLY_TRUE"
    HISTORICALLY_TRUE = "HISTORICALLY_TRUE"
    OUTDATED = "OUTDATED"
    SUPERSEDED = "SUPERSEDED"
    CURRENTLY_FALSE = "CURRENTLY_FALSE"
    CONTRADICTED = "CONTRADICTED"
    CONFLICTING = "CONFLICTING"
    UNKNOWN = "UNKNOWN"


class SourceType(str, Enum):
    """Classification of evidence source types (tiers)."""
    # Tier 1
    OFFICIAL_PRIMARY = "OFFICIAL_PRIMARY"
    GOVERNMENT = "GOVERNMENT"
    ACADEMIC = "ACADEMIC"
    STANDARDS = "STANDARDS"
    # Tier 2
    DOCUMENTATION = "DOCUMENTATION"
    OFFICIAL_ANNOUNCEMENT = "OFFICIAL_ANNOUNCEMENT"
    REPOSITORY = "REPOSITORY"
    # Tier 3
    REPUTABLE_NEWS = "REPUTABLE_NEWS"
    TECHNICAL_PUBLICATION = "TECHNICAL_PUBLICATION"
    # Tier 4
    COMMUNITY = "COMMUNITY"
    SOCIAL_MEDIA = "SOCIAL_MEDIA"
    UNKNOWN = "UNKNOWN"


class DomainVolatility(str, Enum):
    """How frequently knowledge in a domain changes."""
    VERY_HIGH = "VERY_HIGH"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    VERY_LOW = "VERY_LOW"


# v0.4 enums

class DriftTaxonomy(str, Enum):
    NO_DRIFT = "NO_DRIFT"
    MODEL_ERROR = "MODEL_ERROR"
    KNOWLEDGE_DRIFT = "KNOWLEDGE_DRIFT"
    UNRESOLVED = "UNRESOLVED"

class DriftType(str, Enum):
    NO_DRIFT = "NO_DRIFT"
    VALUE_DRIFT = "VALUE_DRIFT"
    RELATIONSHIP_DRIFT = "RELATIONSHIP_DRIFT"
    NUMERICAL_DRIFT = "NUMERICAL_DRIFT"
    STATUS_DRIFT = "STATUS_DRIFT"
    ADDITION_DRIFT = "ADDITION_DRIFT"
    REMOVAL_DRIFT = "REMOVAL_DRIFT"
    TEMPORAL_STATE_DRIFT = "TEMPORAL_STATE_DRIFT"
    POLICY_DRIFT = "POLICY_DRIFT"
    ENTITY_DRIFT = "ENTITY_DRIFT"
    MULTI_HOP_DRIFT = "MULTI_HOP_DRIFT"
    PARTIAL_DRIFT = "PARTIAL_DRIFT"
    UNKNOWN_DRIFT = "UNKNOWN_DRIFT"

class TemporalIntent(str, Enum):
    CURRENT = "CURRENT"
    HISTORICAL = "HISTORICAL"
    FUTURE = "FUTURE"
    RANGE = "RANGE"
    STATIC = "STATIC"
    UNKNOWN = "UNKNOWN"

class EvidenceStatus(str, Enum):
    SUPPORTED = "SUPPORTED"
    LIKELY_SUPPORTED = "LIKELY_SUPPORTED"
    UNCERTAIN = "UNCERTAIN"
    CONFLICTING_EVIDENCE = "CONFLICTING_EVIDENCE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


# v0.3 enums

class TemporalEventType(str, Enum):
    """Types of temporal events detected in evidence."""
    RELEASED = "RELEASED"
    UPDATED = "UPDATED"
    DEPRECATED = "DEPRECATED"
    REMOVED = "REMOVED"
    REPLACED = "REPLACED"
    INTRODUCED = "INTRODUCED"
    DISCONTINUED = "DISCONTINUED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    AMENDED = "AMENDED"
    SUPERSEDED = "SUPERSEDED"
    ANNOUNCED = "ANNOUNCED"
    CHANGED = "CHANGED"
    EXPIRED = "EXPIRED"
    BECAME_EFFECTIVE = "BECAME_EFFECTIVE"


class DriftSeverity(str, Enum):
    """Severity of detected knowledge drift."""
    NO_DRIFT = "NO_DRIFT"
    MINOR_DRIFT = "MINOR_DRIFT"
    SIGNIFICANT_DRIFT = "SIGNIFICANT_DRIFT"
    CRITICAL_DRIFT = "CRITICAL_DRIFT"
    UNKNOWN = "UNKNOWN"


class QueryTemporalType(str, Enum):
    """Temporal intent of a user query."""
    CURRENT = "CURRENT"
    HISTORICAL = "HISTORICAL"
    DATE_SPECIFIC = "DATE_SPECIFIC"
    TIME_RANGE = "TIME_RANGE"
    TEMPORALLY_UNSPECIFIED = "TEMPORALLY_UNSPECIFIED"


class VerificationIntervalCategory(str, Enum):
    """Recommended verification frequency."""
    VERY_SHORT = "VERY_SHORT"
    SHORT = "SHORT"
    MODERATE = "MODERATE"
    LONG = "LONG"
    VERY_LONG = "VERY_LONG"


# ──────────────────────────────────────────────
# Request / Response
# ──────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    """Input from the user.
    
    v0.3: Added optional reference_date for historical queries.
    v0.5: Added execution mode ('fast' for 15-25s or 'think' for deep research).
    """
    question: str = Field(..., min_length=1, max_length=2000, description="The user question to analyze")
    reference_date: Optional[str] = Field(None, description="Reference date for historical queries (YYYY-MM-DD)")
    mode: Optional[str] = Field("fast", description="Execution mode: 'fast' (15-25s shared evidence) or 'think' (deep research)")


# ──────────────────────────────────────────────
# Pipeline Data Models
# ──────────────────────────────────────────────

class LLMResponse(BaseModel):
    """Raw response from the LLM provider."""
    model_config = {"protected_namespaces": ()}
    answer: str
    model_name: str
    timestamp: datetime


class TemporalSensitivity(BaseModel):
    """Temporal sensitivity classification for a claim."""
    level: TemporalSensitivityLevel
    reason: str



class SourceImportance(BaseModel):
    authority: float = 0.0
    relevance: float = 0.0
    directness: float = 0.0
    recency: float = 0.0
    temporal_alignment: float = 0.0
    specificity: float = 0.0
    provenance: float = 0.0
    independence: float = 0.0
    corroboration: float = 0.0
    freshness: float = 0.0
    final_score: float = 0.0

class WorldState(BaseModel):
    entity: str
    relation: str
    value: str
    valid_from: Optional[str] = None
    valid_until: Optional[str] = None
    confidence: float = 0.0
    supporting_sources: List[str] = Field(default_factory=list)


class EvidenceItem(BaseModel):
    """A single piece of retrieved evidence.

    v0.2: Added source_domain, publication_date, last_updated_date,
    source_type, and credibility_score fields.
    """
    evidence_id: str
    title: str
    url: str
    snippet: str
    source: str
    retrieved_at: datetime
    # v0.2 fields
    source_domain: Optional[str] = None
    publication_date: Optional[datetime] = None
    last_updated_date: Optional[datetime] = None
    source_type: SourceType = SourceType.UNKNOWN
    credibility_score: Optional[float] = Field(None, ge=0.0, le=1.0)
    # v0.4
    importance: Optional[SourceImportance] = None


class Verification(BaseModel):
    """Verification result for a claim against evidence."""
    status: VerificationStatus
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str
    evidence_ids: List[str] = Field(default_factory=list)


class Freshness(BaseModel):
    """MVP heuristic freshness score. NOT a scientifically validated metric.
    
    v0.3: Added raw_signals and weights for formal freshness model transparency.
    """
    score: int = Field(ge=0, le=100, description="MVP heuristic freshness score (0-100)")
    risk: TemporalRisk
    reason: str
    # v0.2: separate signal components for transparency
    signals: Optional[Dict[str, Any]] = None
    # v0.3: formal model components
    raw_signals: Optional[Dict[str, float]] = None
    weights: Optional[Dict[str, float]] = None


class TimelineEvent(BaseModel):
    """A single event in the evidence timeline for a claim."""
    date: Optional[datetime] = None
    date_text: str = ""
    description: str
    source_url: Optional[str] = None
    source_title: Optional[str] = None
    is_current: bool = False
    event_type: Optional[TemporalEventType] = None


# v0.3 Models

class TemporalEvent(BaseModel):
    """A detected temporal event from evidence analysis."""
    event_id: str
    event_type: TemporalEventType
    subject: str
    object_value: Optional[str] = None
    event_date: Optional[datetime] = None
    event_date_text: Optional[str] = None
    source_url: Optional[str] = None
    source_title: Optional[str] = None
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)


class DriftAnalysis(BaseModel):
    """Knowledge drift analysis for a single claim."""
    severity: DriftSeverity = DriftSeverity.UNKNOWN
    drift_score: float = Field(ge=0.0, le=1.0, default=0.0)
    description: str = ""
    # Transition detection
    previous_state: Optional[str] = None
    current_state: Optional[str] = None
    transition_events: List[TemporalEvent] = Field(default_factory=list)
    # Signals that contributed to the analysis
    signals: Optional[Dict[str, Any]] = None


class WhatChanged(BaseModel):
    """Explanation of temporal drift for a stale claim."""
    original_claim: str
    historical_truth: Optional[str] = None
    last_valid_date: Optional[str] = None
    change_detected: str = ""
    change_date: Optional[str] = None
    current_state: str = ""
    evidence_summary: str = ""
    freshness_score: int = 0
    recommended_action: str = ""


class VerificationInterval(BaseModel):
    """Recommended verification interval based on predicted risk."""
    category: VerificationIntervalCategory
    reason: str
    # These are engineering defaults, NOT scientifically learned values
    configurable: bool = True


class PredictiveRisk(BaseModel):
    """Predictive temporal risk assessment.
    
    IMPORTANT: This is an estimate, NOT a guaranteed prediction.
    Clearly labeled as such.
    """
    knowledge_volatility: DomainVolatility
    expected_drift_risk: TemporalRisk
    recommended_interval: VerificationInterval
    signals: Optional[Dict[str, Any]] = None


class Claim(BaseModel):
    """A single extracted factual claim with all analysis results.

    v0.2: Added structured claim fields, temporal status, and timeline.
    v0.3: Added drift_analysis, what_changed, predictive_risk, events.
    """
    model_config = {"protected_namespaces": ()}
    claim_id: str
    text: str
    claim_type: str
    # v0.2: structured claim decomposition
    subject: Optional[str] = None
    predicate: Optional[str] = None
    object_value: Optional[str] = None
    time_reference: Optional[str] = None
    claimed_valid_from: Optional[datetime] = None
    claimed_valid_until: Optional[datetime] = None
    model_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    # Analysis results
    temporal_sensitivity: Optional[TemporalSensitivity] = None
    temporal_status: TemporalStatus = TemporalStatus.UNKNOWN
    verification: Optional[Verification] = None
    freshness: Optional[Freshness] = None
    evidence: List[EvidenceItem] = Field(default_factory=list)
    timeline: List[TimelineEvent] = Field(default_factory=list)
    # v0.2: whether real-time verification was triggered
    verification_skipped: bool = False
    skip_reason: Optional[str] = None
    # v0.3: new analysis fields
    temporal_events: List[TemporalEvent] = Field(default_factory=list)
    drift_analysis: Optional[DriftAnalysis] = None
    what_changed: Optional[WhatChanged] = None
    predictive_risk: Optional[PredictiveRisk] = None
    # v0.3: separate evidence confidence from model confidence
    evidence_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)


class OverallAssessment(BaseModel):
    """Aggregate assessment across all claims.
    
    v0.3: Added model_confidence and evidence_confidence as separate signals.
    """
    model_config = {"protected_namespaces": ()}
    answer_confidence: float = Field(ge=0.0, le=1.0)
    knowledge_freshness: int = Field(ge=0, le=100)
    temporal_risk: TemporalRisk
    # v0.3: separate model vs evidence confidence
    model_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    evidence_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    # v0.3: drift summary
    drift_detected: int = 0
    claims_stale: int = 0


class PipelineMetadata(BaseModel):
    """Metadata about the pipeline execution."""
    model_config = {"protected_namespaces": ()}
    model_used: str
    timestamp: datetime
    pipeline_duration_ms: int
    mode: Optional[str] = "fast"
    # v0.2: observability fields
    pipeline_id: Optional[str] = None
    claims_extracted: int = 0
    verification_triggered: int = 0
    verification_skipped: int = 0
    search_count: int = 0
    evidence_count: int = 0
    graph_updates: int = 0
    # v0.3: per-step latency tracking
    latency_breakdown: Optional[Dict[str, int]] = None
    api_calls: Optional[Dict[str, int]] = None


class VerificationMetadata(BaseModel):
    """Detailed verification metadata for transparency."""
    llm_provider: str = ""
    evidence_provider: str = ""
    embedding_provider: str = ""
    vector_store_available: bool = False
    graph_store_available: bool = False
    database_available: bool = False


class AnalyzeResponse(BaseModel):
    """Full structured response from the analysis pipeline.

    v0.3: Added reference_date, drift_analysis, what_changed,
    query_temporal_type, and provenance fields.
    """
    query: str
    reference_date: Optional[str] = None
    query_temporal_type: QueryTemporalType = QueryTemporalType.CURRENT
    generated_answer: str
    claims: List[Claim]
    overall: OverallAssessment
    final_answer: str
    warnings: List[str] = Field(default_factory=list)
    sources: List[str] = Field(default_factory=list)
    metadata: PipelineMetadata
    # v0.2 additions
    timeline: List[TimelineEvent] = Field(default_factory=list)
    verification_metadata: Optional[VerificationMetadata] = None
    # v0.3 additions
    drift_summary: Optional[Dict[str, Any]] = None
    what_changed: List[WhatChanged] = Field(default_factory=list)

    # v0.4 dual-model response structure
    frozen_model: Optional[Dict[str, Any]] = None
    current_state: Optional[Dict[str, Any]] = None
    temporal_analysis: Optional[Dict[str, Any]] = None
    source_analysis: Optional[Dict[str, Any]] = None
    drift: Optional[Dict[str, Any]] = None
    historical_analysis: Optional[Dict[str, Any]] = None
    evidence_status: Optional[str] = None



class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    timestamp: datetime
    llm_provider: str
    evidence_provider: str
    # v0.2
    vector_store: str = "unavailable"
    graph_store: str = "unavailable"
    database: str = "unavailable"


# ──────────────────────────────────────────────
# Evaluation Models (v0.3)
# ──────────────────────────────────────────────

class EvaluationClaim(BaseModel):
    """A single claim in the evaluation benchmark dataset."""
    claim_id: str
    domain: str
    claim: str
    creation_date: str
    reference_date: Optional[str] = None
    original_truth: str
    last_valid_date: Optional[str] = None
    current_truth: str
    change_type: str  # e.g., "superseded", "deprecated", "unchanged"
    source: str


class EvaluationResult(BaseModel):
    """Result of evaluating a single claim against ground truth."""
    claim_id: str
    predicted_status: TemporalStatus
    ground_truth_status: str
    predicted_freshness: int
    correct: bool
    # v0.3 metrics
    temporal_risk_predicted: Optional[TemporalRisk] = None
    drift_severity_predicted: Optional[DriftSeverity] = None


class EvaluationMetrics(BaseModel):
    """Aggregate evaluation metrics."""
    total_claims: int = 0
    time_sensitive_claims: int = 0
    verified_claims: int = 0
    drift_detected: int = 0
    # Core metrics
    temporal_status_accuracy: Optional[float] = None
    temporal_detection_recall: Optional[float] = None  # TDR
    stale_claim_rate: Optional[float] = None  # SCR
    false_freshness_rate: Optional[float] = None  # FFR
    false_staleness_rate: Optional[float] = None
    freshness_estimation_error: Optional[float] = None
    verification_accuracy: Optional[float] = None
    # Confusion matrix data
    confusion_matrix: Optional[Dict[str, Dict[str, int]]] = None
    # Per-domain breakdown
    domain_breakdown: Optional[Dict[str, Dict[str, Any]]] = None


class ExperimentRecord(BaseModel):
    """Record of a single evaluation experiment run."""
    model_config = {"protected_namespaces": ()}
    
    experiment_id: str
    timestamp: datetime
    dataset_version: str
    model: str
    model_version: Optional[str] = None
    prompt_version: Optional[str] = None
    reference_date: Optional[str] = None
    claims_count: int = 0
    correct_predictions: int = 0
    incorrect_predictions: int = 0
    metrics: Optional[EvaluationMetrics] = None
