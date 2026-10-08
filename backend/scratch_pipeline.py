import re

with open("app/services/pipeline.py", "r", encoding="utf-8") as f:
    content = f.read()

new_pipeline = """
class AnalysisPipeline:
    \"\"\"End-to-end v0.4 Dual-Model pipeline orchestrator.\"\"\"

    def __init__(self):
        from app.services.llm_service import DualModelService
        from app.services.temporal_intent import TemporalIntentService
        from app.services.query_planner import QueryPlanner
        from app.services.search_orchestrator import SearchOrchestrator
        from app.services.evidence_coverage import EvidenceCoverageAnalyzer
        from app.services.world_state import WorldStateEngine
        from app.services.drift_classifier import DriftClassifier
        from app.services.response_generator import ResponseGenerator
        from app.services.claim_extractor import ClaimExtractor
        
        self.llm_service = DualModelService()
        self.intent_service = TemporalIntentService(self.llm_service)
        self.query_planner = QueryPlanner(self.llm_service)
        self.search_orchestrator = SearchOrchestrator()
        self.coverage_analyzer = EvidenceCoverageAnalyzer()
        self.world_state_engine = WorldStateEngine(self.llm_service)
        self.drift_classifier = DriftClassifier()
        self.response_generator = ResponseGenerator(self.llm_service)
        self.claim_extractor = ClaimExtractor(self.llm_service)
        
        # Keep empty for backward comp API schema
        self._vector_store = None
        self._graph_service = None
        self._db_service = None
        
        logger.info("v0.4 AnalysisPipeline initialized")

    async def _init_optional_services(self):
        pass

    async def analyze(self, request: AnalyzeRequest) -> AnalyzeResponse:
        start_time = time.time()
        question = request.question
        
        # 1. Temporal Intent
        intent_data = await self.intent_service.analyze_intent(question, request.reference_date)
        intent = intent_data["intent"]
        volatility = intent_data["volatility_level"]
        
        # 2. Frozen Model Initial Answer
        frozen_response = await self.llm_service.generate_frozen_answer(question)
        claims = await self.claim_extractor.extract_claims(frozen_response.answer)
        
        # 3. Iterative Evidence Retrieval (Simplified to 1 iteration for now, scalable to N)
        queries = await self.query_planner.generate_initial_queries(question, intent, volatility)
        evidence = []
        for claim in claims:
            # We fetch evidence per claim for targeted world state
            claim_evidence = await self.search_orchestrator.gather_evidence(queries + [claim.text], claim)
            evidence.extend(claim_evidence)
            claim.evidence = claim_evidence
            
            # 4. Reconstruct World State for the claim
            ws_data = await self.world_state_engine.reconstruct_state(claim, claim_evidence)
            world_state = ws_data["world_state"]
            
            # 5. Classify Drift
            drift_data = self.drift_classifier.classify_drift(claim, world_state, intent)
            claim.temporal_status = TemporalStatus.CURRENTLY_TRUE if drift_data["drift_type"] == "NO_DRIFT" else TemporalStatus.OUTDATED
            
        # 6. Generate Final Response using Current Model
        final_answer = await self.response_generator.generate_final_response(
            question=question,
            initial_answer=frozen_response.answer,
            claims=claims,
            # Pass evidence to generator if needed
        )
        
        # Build V0.4 output
        meta = PipelineMetadata(
            model_used=frozen_response.model_name,
            timestamp=datetime.now(timezone.utc),
            pipeline_duration_ms=int((time.time() - start_time) * 1000)
        )
        
        overall = OverallAssessment(
            answer_confidence=0.8,
            knowledge_freshness=80,
            temporal_risk=TemporalRisk.LOW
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

"""

content = re.sub(
    r"class AnalysisPipeline:.*",
    new_pipeline,
    content,
    flags=re.DOTALL
)

with open("app/services/pipeline.py", "w", encoding="utf-8") as f:
    f.write(content)
print("Updated pipeline.py successfully.")
