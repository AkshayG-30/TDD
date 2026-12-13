"""API routes for the Temporal Knowledge Drift Detection system."""

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app.core.logging import get_logger
from app.models.schemas import AnalyzeRequest, AnalyzeResponse, HealthResponse
from app.services.pipeline import AnalysisPipeline

logger = get_logger("api")

router = APIRouter(prefix="/api", tags=["analysis"])

def get_pipeline() -> AnalysisPipeline:
    """Return an active AnalysisPipeline instance with latest settings."""
    return AnalysisPipeline()


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_question(request: AnalyzeRequest):
    """Analyze a question for temporal knowledge drift.
    
    This endpoint runs the full pipeline:
    1. Generate LLM answer
    2. Extract factual claims
    3. Classify temporal sensitivity
    4. Estimate temporal risk (v0.2)
    5. Skip low-risk claims (v0.2)
    6. Retrieve current evidence
    7. Analyze source credibility (v0.2)
    8. Detect temporal conflicts (v0.2)
    9. Verify claims against evidence
    10. Store in vector/graph databases (v0.2)
    11. Score knowledge freshness
    12. Generate final corrected answer
    13. Persist metadata (v0.2)
    """
    logger.info(f"Received analysis request: {request.question[:100]}...")

    try:
        pipeline = get_pipeline()
        response = await pipeline.analyze(request)
        return response
    except Exception as e:
        logger.error(f"Analysis failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Analysis pipeline error: {str(e)}",
        )


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint with v0.2 service status."""
    from app.core.config import get_settings
    settings = get_settings()

    # Check optional services
    vector_status = "unavailable"
    graph_status = "unavailable"
    db_status = "unavailable"

    pipeline = get_pipeline()
    if pipeline._vector_store and pipeline._vector_store.is_available:
        vector_status = "connected"
    if pipeline._graph_service and pipeline._graph_service.is_available:
        graph_status = "connected"
    if pipeline._db_service and pipeline._db_service.is_available:
        db_status = "connected"

    return HealthResponse(
        status="healthy",
        timestamp=datetime.now(timezone.utc),
        llm_provider=settings.llm_provider,
        evidence_provider=settings.evidence_provider,
        vector_store=vector_status,
        graph_store=graph_status,
        database=db_status,
    )


@router.get("/system")
async def system_status():
    """Detailed subsystem diagnostics for the Research Dashboard."""
    from app.core.config import get_settings
    settings = get_settings()

    vector_status = "unavailable"
    graph_status = "unavailable"
    db_status = "unavailable"

    pipeline = get_pipeline()
    if pipeline._vector_store and pipeline._vector_store.is_available:
        vector_status = "connected"
    if pipeline._graph_service and pipeline._graph_service.is_available:
        graph_status = "connected"
    if pipeline._db_service and pipeline._db_service.is_available:
        db_status = "connected"

    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc),
        "llm_provider": settings.llm_provider,
        "frozen_model": getattr(settings, "frozen_model_name", "llama-3.3-70b-versatile"),
        "current_model": getattr(settings, "current_model_name", "llama-3.3-70b-versatile"),
        "evidence_provider": settings.evidence_provider,
        "vector_store": vector_status,
        "graph_store": graph_status,
        "database": db_status,
        "framework_version": "v0.4",
        "active_modules": [
            "temporal_intent", "dual_model", "claim_extraction",
            "search_orchestration", "source_intelligence", "temporal_processing",
            "source_independence", "world_state", "drift_detection",
            "evidence_coverage", "evaluation", "dashboard", "drift_classification"
        ]
    }


@router.get("/evaluate")
async def get_evaluation_metrics():
    """Return measured benchmark output only.

    This endpoint deliberately does not synthesize defaults or estimate missing
    metrics. A missing artifact is reported as unavailable so research consumers
    cannot mistake illustrative values for measured results.
    """
    import json
    from pathlib import Path

    possible_paths = [
        Path("evaluation/results/metrics.json"),
        Path("../evaluation/results/metrics.json"),
        Path(__file__).parent.parent.parent / "evaluation" / "results" / "metrics.json",
        Path(__file__).parent.parent.parent.parent / "evaluation" / "results" / "metrics.json",
    ]

    metrics_file = next((path for path in possible_paths if path.is_file()), None)
    if metrics_file is None:
        return {
            "status": "unavailable",
            "reason": "No measured metrics artifact exists. Run POST /api/evaluate/run to execute the benchmark.",
            "metrics": None,
        }

    try:
        with metrics_file.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        logger.exception("Unable to read evaluation artifact %s", metrics_file)
        raise HTTPException(
            status_code=500,
            detail=f"Evaluation artifact could not be read: {type(exc).__name__}",
        )

    if not isinstance(data, dict) or not isinstance(data.get("metrics"), dict):
        raise HTTPException(
            status_code=422,
            detail="Evaluation artifact does not contain a valid 'metrics' object.",
        )

    return {
        "status": "available",
        "artifact": str(metrics_file),
        "timestamp": data.get("timestamp"),
        "metrics": data["metrics"],
        "provenance": data.get("provenance"),
    }


@router.post("/evaluate/run")
async def run_evaluation_benchmark():
    """Run the benchmark evaluation across all dataset claims."""
    from app.services.evaluation_service import EvaluationService
    es = EvaluationService()
    dataset = es.load_dataset()
    if not dataset:
        raise HTTPException(status_code=404, detail="Benchmark claims dataset not found")

    pipeline = get_pipeline()
    results = []
    for item in dataset:
        req = AnalyzeRequest(question=item.claim, reference_date=item.reference_date)
        try:
            res = await pipeline.analyze(req)
            if res.claims:
                c = res.claims[0]
                result = es.compare_prediction(
                    predicted_status=c.temporal_status,
                    ground_truth_status=item.change_type,
                    predicted_freshness=c.freshness.score if c.freshness else 50,
                    predicted_risk=c.predictive_risk.expected_drift_risk if c.predictive_risk else None,
                    predicted_drift=c.drift_analysis.severity if c.drift_analysis else None,
                    claim_id=item.claim_id,
                )
                results.append(result)
        except Exception as e:
            logger.warning(f"Error evaluating claim {item.claim_id}: {e}")

    metrics = es.compute_metrics(results, dataset)
    output_dir = Path("evaluation/results")
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = str(output_dir / "metrics.json")
    es.export_results(results, metrics, json_path, format="json")

    return await get_evaluation_metrics()
