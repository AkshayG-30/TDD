"""Run v0.3 Evaluation Benchmark.

Runs the pipeline against claims.jsonl and outputs research artifacts.
"""

import asyncio
import json
import os
from pathlib import Path

from app.core.logging import get_logger
from app.models.schemas import AnalyzeRequest, TemporalStatus
from app.services.evaluation_service import EvaluationService
from app.services.pipeline import AnalysisPipeline

logger = get_logger("evaluation_runner")

async def run():
    print("Initializing v0.3 Temporal Intelligence Pipeline...")
    pipeline = AnalysisPipeline()
    eval_service = EvaluationService()
    
    claims_path = os.path.join(Path(__file__).parent.parent, "evaluation", "claims.jsonl")
    if not os.path.exists(claims_path):
        print(f"Dataset not found at {claims_path}")
        return
        
    dataset = eval_service.load_dataset()
    if not dataset:
        print("Empty dataset.")
        return
        
    print(f"\nLoaded {len(dataset)} evaluation claims.")
    print("Running pipeline...\n")
    
    results = []
    
    for i, item in enumerate(dataset):
        print(f"[{i+1}/{len(dataset)}] Evaluating: {item.claim[:50]}...")
        req = AnalyzeRequest(question=item.claim, reference_date=item.reference_date)
        
        try:
            # We bypass the full API and call pipeline directly
            res = await pipeline.analyze(req)
            
            # Use the first claim's status since we feed exactly one claim as a query
            if res.claims:
                c = res.claims[0]
                result = eval_service.compare_prediction(
                    predicted_status=c.temporal_status,
                    ground_truth_status=item.change_type,
                    predicted_freshness=c.freshness.score if c.freshness else 50,
                    predicted_risk=c.predictive_risk.expected_drift_risk if c.predictive_risk else None,
                    predicted_drift=c.drift_analysis.severity if c.drift_analysis else None,
                    claim_id=item.claim_id,
                )
                results.append(result)
            else:
                print(f"  -> WARNING: No claims extracted for {item.claim_id}")
        except Exception as e:
            print(f"  -> ERROR: {e}")
            
    print("\nComputing metrics...")
    metrics = eval_service.compute_metrics(results, dataset)
    
    print("\n--- v0.3 Research Metrics ---")
    print(f"Total Claims: {metrics.total_claims}")
    print(f"Time-Sensitive Claims: {metrics.time_sensitive_claims}")
    print(f"Drift Detected: {metrics.drift_detected}")
    if metrics.temporal_status_accuracy:
        print(f"Status Accuracy: {metrics.temporal_status_accuracy * 100:.1f}%")
    if metrics.temporal_detection_recall:
        print(f"Temporal Detection Recall (TDR): {metrics.temporal_detection_recall * 100:.1f}%")
    if metrics.false_freshness_rate:
        print(f"False Freshness Rate (FFR): {metrics.false_freshness_rate * 100:.1f}%")
        
    print("\nExporting artifacts...")
    os.makedirs(os.path.join("evaluation", "results"), exist_ok=True)
    json_path = os.path.join("evaluation", "results", "metrics.json")
    csv_path = os.path.join("evaluation", "results", "results.csv")
    
    eval_service.export_results(results, metrics, json_path, format="json")
    eval_service.export_results(results, metrics, csv_path, format="csv")
    
    print(f"Artifacts saved to {json_path} and {csv_path}")
    print("v0.3 Evaluation Complete.")

if __name__ == "__main__":
    asyncio.run(run())
