import asyncio
import json
import os
from pathlib import Path

from app.core.logging import get_logger
from app.models.schemas import AnalyzeRequest
from app.services.pipeline import AnalysisPipeline

logger = get_logger("evaluation_runner")

async def run():
    print("Initializing v0.4 Dual-Model Temporal Intelligence Pipeline...")
    pipeline = AnalysisPipeline()
    
    dataset_path = os.path.join(Path(__file__).parent, "evaluation", "datasets", "v04_benchmark.jsonl")
    if not os.path.exists(dataset_path):
        print(f"Dataset not found at {dataset_path}")
        return
        
    dataset = []
    with open(dataset_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                dataset.append(json.loads(line))
        
    print(f"\nLoaded {len(dataset)} evaluation questions.")
    print("Running pipeline...\n")
    
    results = []
    drift_detected = 0
    correct_intent = 0
    
    # We create an artifact folder for outputs
    output_dir = os.path.join(Path(__file__).parent, "evaluation", "results")
    os.makedirs(output_dir, exist_ok=True)
    
    for i, item in enumerate(dataset):
        print(f"[{i+1}/{len(dataset)}] Evaluating: {item['question'][:50]}...")
        req = AnalyzeRequest(question=item["question"])
        
        try:
            res = await pipeline.analyze(req)
            
            intent = res.temporal_analysis.get("intent").value if hasattr(res.temporal_analysis.get("intent"), "value") else str(res.temporal_analysis.get("intent"))
            if intent == item["expected_intent"]:
                correct_intent += 1
                
            has_drift = any(c.temporal_status.value == "OUTDATED" for c in res.claims) if res.claims else False
            if has_drift:
                drift_detected += 1
                
            results.append({
                "id": item["id"],
                "question": item["question"],
                "expected_intent": item["expected_intent"],
                "predicted_intent": intent,
                "has_drift": has_drift,
                "frozen_answer": res.frozen_model.get("answer") if res.frozen_model else "",
                "final_answer": res.final_answer
            })
            
            print(f"  -> Intent: {intent} (Expected: {item['expected_intent']}) | Drift: {has_drift}")
        except Exception as e:
            print(f"  -> Failed: {e}")
            
    print("\n--- Evaluation Complete ---")
    print(f"Total processed: {len(results)}")
    print(f"Correct Intent: {correct_intent}/{len(results)} ({(correct_intent/len(results))*100:.1f}%)")
    print(f"Drift Detected in: {drift_detected}/{len(results)} questions")
    
    # Save results
    metrics_path = os.path.join(output_dir, "v04_metrics.json")
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump({
            "total": len(results),
            "correct_intent_acc": correct_intent / len(results) if len(results) else 0,
            "drift_detected_count": drift_detected
        }, f, indent=2)
        
    print(f"Saved metrics to {metrics_path}")

if __name__ == "__main__":
    asyncio.run(run())
