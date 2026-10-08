"""Database Service — saves pipeline metadata to PostgreSQL.

Provides graceful degradation if the database is unavailable.
"""

from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_sessionmaker
from app.core.logging import get_logger
from app.models.db_models import ClaimRecord, EvidenceRecord, PipelineRun
from app.models.schemas import AnalyzeResponse

logger = get_logger("db_service")


class DatabaseService:
    """Service to persist pipeline execution metadata."""

    def __init__(self):
        self._sessionmaker = get_sessionmaker()

    @property
    def is_available(self) -> bool:
        """Check if database is configured and available."""
        return self._sessionmaker is not None

    async def save_pipeline_run(self, response: AnalyzeResponse) -> Optional[str]:
        """Save a complete pipeline run to PostgreSQL.
        
        Args:
            response: The completed AnalyzeResponse from the pipeline.
            
        Returns:
            The generated pipeline run ID, or None if save failed/DB unavailable.
        """
        if not self.is_available:
            logger.debug("Database not available, skipping save.")
            return None

        try:
            async with self._sessionmaker() as session:
                async with session.begin():
                    # 1. Create PipelineRun
                    run = PipelineRun(
                        query_text=response.query,
                        duration_ms=response.metadata.pipeline_duration_ms,
                        llm_model=response.metadata.model_used,
                        evidence_provider="serpapi",  # Typically SerpAPI
                        answer_confidence=response.overall.answer_confidence,
                        knowledge_freshness=response.overall.knowledge_freshness,
                        temporal_risk=response.overall.temporal_risk.value,
                        claims_extracted=response.metadata.claims_extracted,
                        verification_triggered=response.metadata.verification_triggered,
                        verification_skipped=response.metadata.verification_skipped,
                        model_confidence=response.overall.model_confidence,
                        reference_date=response.reference_date,
                        drift_detected=response.overall.drift_detected,
                        claims_stale=response.overall.claims_stale,
                    )
                    session.add(run)
                    await session.flush()  # To get run.id

                    # 2. Create ClaimRecords
                    for claim in response.claims:
                        claim_record = ClaimRecord(
                            run_id=run.id,
                            text=claim.text,
                            claim_type=claim.claim_type,
                            sensitivity_level=claim.temporal_sensitivity.level.value if claim.temporal_sensitivity else None,
                            temporal_status=claim.temporal_status.value,
                            freshness_score=claim.freshness.score if claim.freshness else None,
                            verification_status=claim.verification.status.value if claim.verification else None,
                            verification_skipped=claim.verification_skipped,
                            model_confidence=claim.model_confidence,
                            drift_severity=claim.drift_analysis.severity.value if claim.drift_analysis else None,
                        )
                        session.add(claim_record)
                        await session.flush()

                        # 3. Create EvidenceRecords
                        for evidence in claim.evidence:
                            evidence_record = EvidenceRecord(
                                claim_id=claim_record.id,
                                title=evidence.title,
                                url=evidence.url,
                                source_domain=evidence.source_domain,
                                source_type=evidence.source_type.value if evidence.source_type else None,
                                credibility_score=evidence.credibility_score,
                                publication_date=evidence.publication_date,
                                last_updated_date=evidence.last_updated_date,
                                retrieved_at=evidence.retrieved_at,
                            )
                            session.add(evidence_record)

                # Commit happens automatically at the end of `async with session.begin()`
                logger.info(f"Saved pipeline run to PostgreSQL (run_id={run.id})")
                return run.id

        except Exception as e:
            logger.error(f"Failed to save pipeline run to PostgreSQL: {e}")
            return None
