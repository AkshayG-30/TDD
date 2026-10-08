"""SQLAlchemy models for metadata and observability storage."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class PipelineRun(Base):
    """Overall execution record for a single analyze request."""
    __tablename__ = "pipeline_runs"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    query_text = Column(Text, nullable=False)
    timestamp = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    duration_ms = Column(Integer, nullable=False)
    
    # Configuration metadata
    llm_model = Column(String, nullable=False)
    evidence_provider = Column(String, nullable=False)
    
    # Overall results
    answer_confidence = Column(Float, nullable=False)
    knowledge_freshness = Column(Integer, nullable=False)
    temporal_risk = Column(String, nullable=False)
    
    # v0.3: Research evaluation fields
    model_confidence = Column(Float, nullable=True)
    reference_date = Column(String, nullable=True)
    drift_detected = Column(Integer, default=0)
    claims_stale = Column(Integer, default=0)
    
    # Observability metrics
    claims_extracted = Column(Integer, default=0)
    verification_triggered = Column(Integer, default=0)
    verification_skipped = Column(Integer, default=0)
    
    # Relationships
    claims = relationship("ClaimRecord", back_populates="run", cascade="all, delete-orphan")


class ClaimRecord(Base):
    """Record of a single claim processed during a pipeline run."""
    __tablename__ = "claim_records"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id = Column(String, ForeignKey("pipeline_runs.id"), nullable=False)
    
    text = Column(Text, nullable=False)
    claim_type = Column(String, nullable=False)
    
    # Temporal classification
    sensitivity_level = Column(String, nullable=True)
    temporal_risk_estimate = Column(String, nullable=True)
    
    # Final analysis results
    temporal_status = Column(String, nullable=False)
    freshness_score = Column(Integer, nullable=True)
    verification_status = Column(String, nullable=True)
    verification_skipped = Column(Boolean, default=False)
    
    # v0.3: Research fields
    model_confidence = Column(Float, nullable=True)
    drift_severity = Column(String, nullable=True)
    
    # Relationships
    run = relationship("PipelineRun", back_populates="claims")
    evidence = relationship("EvidenceRecord", back_populates="claim", cascade="all, delete-orphan")


class EvidenceRecord(Base):
    """Record of evidence retrieved for a claim."""
    __tablename__ = "evidence_records"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    claim_id = Column(String, ForeignKey("claim_records.id"), nullable=False)
    
    title = Column(Text, nullable=False)
    url = Column(Text, nullable=False)
    source_domain = Column(String, nullable=True)
    source_type = Column(String, nullable=True)
    credibility_score = Column(Float, nullable=True)
    
    # Temporal attributes
    publication_date = Column(DateTime(timezone=True), nullable=True)
    last_updated_date = Column(DateTime(timezone=True), nullable=True)
    retrieved_at = Column(DateTime(timezone=True), nullable=False)
    
    # Vector DB reference
    qdrant_chunk_id = Column(String, nullable=True)
    
    # Relationships
    claim = relationship("ClaimRecord", back_populates="evidence")
