"""Pipeline Orchestrator — coordinates all services for end-to-end analysis.

v0.5: Optimized for performance with parallelized pipeline stages.

Pipeline Flow:
  1. LLM Answer + Intent Analysis (PARALLEL)
  2. Claim Extraction
  3. Query Planning
  4. Per-claim processing:
     a. Temporal Sensitivity + Evidence Retrieval (PARALLEL)
     b. Evidence Coverage + Event Extraction (LOCAL — fast)
     c. World State + Verification (PARALLEL)
     d. Conflict Detection + Drift Classification (LOCAL — fast)
     e. Drift Detection + Freshness Scoring (LOCAL — fast)
  5. Response Generation
  6. Overall Assessment
"""

import asyncio
import time
import uuid
from datetime import datetime, timezone

from app.core.logging import get_logger, log_pipeline_event
from app.models.schemas import (
    AnalyzeRequest, AnalyzeResponse, OverallAssessment, PipelineMetadata,
    TemporalSensitivityLevel, TemporalStatus, TimelineEvent,
    VerificationMetadata, TemporalRisk, DriftSeverity,
    VerificationStatus, DriftType,
)
from app.services.llm_service import DualModelService, LLMService
from app.services.claim_extractor import ClaimExtractor
from app.services.temporal_classifier import TemporalSensitivityClassifier
from app.services.evidence_retriever import EvidenceRetriever
from app.services.claim_verifier import ClaimVerifier
from app.services.freshness_scorer import FreshnessScorer
from app.services.response_generator import ResponseGenerator
from app.services.source_credibility import SourceCredibilityClassifier
from app.services.domain_volatility import DomainVolatilityEstimator
from app.services.temporal_conflict import TemporalConflictDetector
from app.services.temporal_event_extractor import TemporalEventExtractor
from app.services.drift_detector import KnowledgeDriftDetector
from app.services.predictive_risk import PredictiveRiskEstimator
from app.services.temporal_intent import TemporalIntentService
from app.services.query_planner import QueryPlanner
from app.services.search_orchestrator import SearchOrchestrator
from app.services.evidence_coverage import EvidenceCoverageAnalyzer
from app.services.world_state import WorldStateEngine
from app.services.drift_classifier import DriftClassifier

logger = get_logger("pipeline")


class AnalysisPipeline:
    """End-to-end v0.5 Dual-Model pipeline orchestrator integrating all 13 research modules."""

    def __init__(self):
        self.llm_service = DualModelService()
        self.intent_service = TemporalIntentService(self.llm_service)
        self.query_planner = QueryPlanner(self.llm_service)
        self.search_orchestrator = SearchOrchestrator()
        self.coverage_analyzer = EvidenceCoverageAnalyzer()
        self.world_state_engine = WorldStateEngine(self.llm_service)
        self.drift_classifier = DriftClassifier()
        self.response_generator = ResponseGenerator(self.llm_service)
        self.claim_extractor = ClaimExtractor(self.llm_service)
        
        # Comprehensive temporal & drift intelligence services
        self.temporal_classifier = TemporalSensitivityClassifier(self.llm_service)
        self.claim_verifier = ClaimVerifier(self.llm_service)
        self.freshness_scorer = FreshnessScorer()
        self.conflict_detector = TemporalConflictDetector()
        self.temporal_event_extractor = TemporalEventExtractor()
        self.drift_detector = KnowledgeDriftDetector()
        self.domain_volatility_estimator = DomainVolatilityEstimator()
        self.predictive_risk_estimator = PredictiveRiskEstimator()
        
        # Keep empty for backward comp API schema
        self._vector_store = None
        self._graph_service = None
        self._db_service = None
        
        logger.info("v0.5 AnalysisPipeline initialized with all services active")

    async def _init_optional_services(self):
        pass

    async def analyze(self, request: AnalyzeRequest) -> AnalyzeResponse:
        start_time = time.time()
        question = request.question
        
        mode = getattr(request, "mode", "fast") or "fast"
        is_fast = mode.lower() == "fast"
        logger.info(f"Pipeline running in mode: {mode.upper()} (is_fast={is_fast})")

        # ── STAGE 1: Intent + Frozen Answer ────────────────────────────────
        if is_fast:
            intent_data = self.intent_service._fallback_intent(question)
            frozen_response = await self.llm_service.generate_frozen_answer(question)
        else:
            intent_task = self.intent_service.analyze_intent(question, request.reference_date)
            frozen_task = self.llm_service.generate_frozen_answer(question)
            intent_data, frozen_response = await asyncio.gather(intent_task, frozen_task)
        
        intent = intent_data["intent"]
        volatility = intent_data["volatility_level"]
        logger.info(f"Stage 1 done: intent={intent}, volatility={volatility}, frozen_model={frozen_response.model_name}")
        
        # ── STAGE 2: Claim Extraction + Query Planning ──────────────────────
        if is_fast:
            claims = await self.claim_extractor.extract_claims(frozen_response.answer)
            queries = [question, f"{question} latest"]
            claims = claims[:2]  # Focus verification on top 2 critical claims for speed
            search_timeout = 15.0
        else:
            claims_task = self.claim_extractor.extract_claims(frozen_response.answer)
            queries_task = self.query_planner.generate_initial_queries(question, intent, volatility)
            claims, queries = await asyncio.gather(claims_task, queries_task)
            queries = queries[:3]
            claims = claims[:3]
            search_timeout = 25.0

        logger.info(f"Stage 2 done: {len(claims)} claims, {len(queries)} queries (timeout={search_timeout}s)")
        
        # Gather general evidence for the query plan once (shared pool)
        general_evidence = []
        if queries:
            try:
                # In fast mode, run the primary query search
                queries_to_run = queries[:1] if is_fast else queries
                general_evidence = await self.search_orchestrator.gather_evidence(
                    queries_to_run, claims[0] if claims else None, timeout=search_timeout
                )
            except Exception as e:
                logger.warning(f"General evidence retrieval failed: {e}")

        # ── STAGE 3: Per-Claim Processing (ALL CLAIMS IN PARALLEL) ───────────
        if claims:
            await asyncio.gather(
                *(self._process_claim(claim, general_evidence, request, intent, is_fast) for claim in claims)
            )
                
        # ── STAGE 4: Response Generation ────────────────────────────────────
        final_answer = await self.response_generator.generate_final_response(
            question=question,
            initial_answer=frozen_response.answer,
            claims=claims,
        )
        
        # ── STAGE 5: Overall Assessment (LOCAL — fast) ──────────────────────
        overall_freshness, overall_risk, overall_confidence = self.freshness_scorer.score_overall(claims)
        
        all_evidence = [e for c in claims for e in c.evidence]
        avg_evidence_cred = (
            sum(e.credibility_score or 0.7 for e in all_evidence) / len(all_evidence)
            if all_evidence else 0.5
        )
        avg_model_conf = (
            sum(c.model_confidence or 0.8 for c in claims) / len(claims)
            if claims else 0.8
        )
        
        drift_count = sum(
            1 for c in claims 
            if (c.drift_analysis and c.drift_analysis.severity != DriftSeverity.NO_DRIFT)
            or (c.temporal_status not in (TemporalStatus.CURRENTLY_TRUE, TemporalStatus.UNKNOWN))
        )
        stale_count = sum(
            1 for c in claims
            if c.temporal_status not in (TemporalStatus.CURRENTLY_TRUE, TemporalStatus.UNKNOWN)
        )
        
        overall = OverallAssessment(
            answer_confidence=overall_confidence,
            knowledge_freshness=overall_freshness,
            temporal_risk=overall_risk,
            model_confidence=round(avg_model_conf, 2),
            evidence_confidence=round(avg_evidence_cred, 2),
            drift_detected=drift_count,
            claims_stale=stale_count
        )
        
        duration_ms = int((time.time() - start_time) * 1000)
        logger.info(f"Pipeline complete in {duration_ms}ms (mode: {mode})")
        
        meta = PipelineMetadata(
            model_used=frozen_response.model_name,
            timestamp=datetime.now(timezone.utc),
            pipeline_duration_ms=duration_ms,
            mode=mode,
            claims_extracted=len(claims),
            verification_triggered=len(claims),
            search_count=len(queries),
            evidence_count=len(all_evidence),
        )

        return AnalyzeResponse(
            query=question,
            generated_answer=frozen_response.answer,
            claims=claims,
            overall=overall,
            final_answer=final_answer,
            metadata=meta,
            frozen_model={"model": frozen_response.model_name, "answer": frozen_response.answer},
            temporal_analysis=intent_data
        )

    async def _process_claim(self, claim, general_evidence, request, intent, is_fast: bool = True):
        """Process a single claim through all analysis stages."""
        # Domain Volatility Estimation (LOCAL — instant)
        domain_name, domain_vol = self.domain_volatility_estimator.estimate(claim.text)
        
        # ── 3a: Temporal Sensitivity + Evidence Retrieval (PARALLEL) ────────
        async def classify_sensitivity():
            if is_fast:
                return self.temporal_classifier._heuristic_classify(claim.text)
            try:
                return await self.temporal_classifier.classify(claim.text)
            except Exception as e:
                logger.warning(f"Temporal sensitivity classification failed for {claim.claim_id}: {e}")
                return None

        async def gather_claim_evidence():
            if is_fast:
                # Fast mode: Share the pre-retrieved general evidence pool directly (no extra search roundtrips)
                return list(general_evidence)[:5]

            # Think mode: Deep per-claim targeted search
            try:
                specific = await self.search_orchestrator.gather_evidence([claim.text], claim, timeout=25.0)
            except Exception as e:
                logger.warning(f"Claim search failed for {claim.claim_id}: {e}")
                specific = []
            
            # Combine targeted claim evidence with general evidence, deduplicating by URL
            seen_urls = set()
            combined = []
            for item in specific + (general_evidence or []):
                if item.url and item.url not in seen_urls:
                    seen_urls.add(item.url)
                    combined.append(item)
                elif not item.url:
                    combined.append(item)
            return combined[:8]

        sensitivity_result, claim_evidence = await asyncio.gather(
            classify_sensitivity(), gather_claim_evidence()
        )
        
        if sensitivity_result:
            claim.temporal_sensitivity = sensitivity_result
        claim.evidence = claim_evidence
        
        # ── 3b: Coverage + Event Extraction (LOCAL — fast) ──────────────────
        try:
            self.coverage_analyzer.evaluate_coverage(claim, claim_evidence)
        except Exception as e:
            logger.debug(f"Coverage evaluation error: {e}")
            
        events = []
        for item in claim_evidence:
            try:
                item_events = self.temporal_event_extractor.extract_from_text(
                    text=item.snippet,
                    source_url=item.url,
                    source_title=item.title,
                    subject_hint=claim.subject or claim.text[:50],
                )
                events.extend(item_events)
            except Exception as e:
                logger.debug(f"Event extraction error: {e}")
        claim.temporal_events = events
        
        # ── 3c: World State + Verification ──────────────────────────────────
        async def verify_claim():
            try:
                return await self.claim_verifier.verify(claim, claim_evidence, request.reference_date)
            except Exception as e:
                logger.warning(f"Verification error: {e}")
                return None

        if is_fast:
            verification = await verify_claim()
            world_state = None
            if verification and claim_evidence:
                from app.models.schemas import WorldState
                val_repr = claim.object_value or claim.text if verification.status == VerificationStatus.SUPPORTED else (
                    claim_evidence[0].snippet[:150] if claim_evidence else "Current Factual State"
                )
                world_state = WorldState(
                    entity=claim.subject or "Entity",
                    relation=claim.predicate or "attribute",
                    value=val_repr,
                    confidence=verification.confidence,
                    supporting_sources=[e.url for e in claim_evidence]
                )
        else:
            async def reconstruct_world():
                return await self.world_state_engine.reconstruct_state(claim, claim_evidence)

            ws_data, verification = await asyncio.gather(
                reconstruct_world(), verify_claim()
            )
            world_state = ws_data.get("world_state")

        if verification:
            claim.verification = verification
            
        # ── 3d: Conflict Detection + Drift Classification (LOCAL — fast) ───
        conflict_status = TemporalStatus.UNKNOWN
        try:
            conflict_status, conflict_reason, conflict_ids = self.conflict_detector.detect(
                claim, claim_evidence, verification.status if verification else None
            )
        except Exception as e:
            logger.warning(f"Conflict detection error: {e}")
            
        drift_data = self.drift_classifier.classify_drift(claim, world_state, intent)
        
        is_supported = (
            (verification and verification.status == VerificationStatus.SUPPORTED) or
            conflict_status == TemporalStatus.CURRENTLY_TRUE
        )
        is_static = (
            claim.temporal_sensitivity and
            claim.temporal_sensitivity.level == TemporalSensitivityLevel.STATIC
        )

        # Prioritize concrete conflict detection or drift classification
        if conflict_status in (TemporalStatus.SUPERSEDED, TemporalStatus.CONTRADICTED):
            claim.temporal_status = conflict_status
        elif verification and verification.status == VerificationStatus.CONTRADICTED:
            claim.temporal_status = TemporalStatus.CONTRADICTED
        elif conflict_status == TemporalStatus.OUTDATED or (verification and verification.status == VerificationStatus.POTENTIALLY_OUTDATED):
            claim.temporal_status = TemporalStatus.OUTDATED
        elif is_supported or (is_static and conflict_status != TemporalStatus.CONFLICTING):
            claim.temporal_status = TemporalStatus.CURRENTLY_TRUE
        elif drift_data.get("drift_type") in (DriftType.NO_DRIFT, "NO_DRIFT"):
            claim.temporal_status = TemporalStatus.CURRENTLY_TRUE
        elif conflict_status == TemporalStatus.CONFLICTING:
            claim.temporal_status = TemporalStatus.CONFLICTING
        elif drift_data.get("drift_type") in (DriftType.NUMERICAL_DRIFT, DriftType.VALUE_DRIFT, "NUMERICAL_DRIFT", "VALUE_DRIFT"):
            claim.temporal_status = TemporalStatus.OUTDATED
        else:
            claim.temporal_status = TemporalStatus.CURRENTLY_TRUE if is_supported else TemporalStatus.UNKNOWN
            
        # ── 3e: Predictive Risk + Freshness + Drift Detection (LOCAL — fast) ──
        try:
            claim.predictive_risk = self.predictive_risk_estimator.estimate(claim, domain_vol)
        except Exception as e:
            logger.warning(f"Predictive risk error: {e}")
            
        try:
            claim.freshness = self.freshness_scorer.score_claim(claim, domain_vol)
        except Exception as e:
            logger.warning(f"Freshness scorer error: {e}")

        try:
            if claim.temporal_status == TemporalStatus.CURRENTLY_TRUE:
                from app.models.schemas import DriftAnalysis
                claim.drift_analysis = DriftAnalysis(
                    severity=DriftSeverity.NO_DRIFT,
                    drift_score=0.0,
                    description="No temporal knowledge drift detected. The claim appears current.",
                )
                claim.what_changed = None
            else:
                drift_analysis = self.drift_detector.analyze(claim, events)
                claim.drift_analysis = drift_analysis
                claim.what_changed = self.drift_detector.generate_what_changed(claim, drift_analysis)
        except Exception as e:
            logger.warning(f"Drift detector error: {e}")
