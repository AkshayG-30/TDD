"""Evaluation Framework — benchmark runner and metrics computation.

Computes: TDR, SCR, FFR, False Staleness Rate, Freshness Estimation Error,
temporal status accuracy, and confusion matrix.

v0.3: Research evaluation service.
"""

import json
import os
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any

from app.core.logging import get_logger
from app.models.schemas import (
    DriftSeverity, EvaluationClaim, EvaluationMetrics,
    EvaluationResult, ExperimentRecord, TemporalRisk, TemporalStatus,
)

logger = get_logger("evaluation")

# Ground truth status mapping
GROUND_TRUTH_TO_STATUS = {
    "currently_true": TemporalStatus.CURRENTLY_TRUE,
    "historically_true": TemporalStatus.HISTORICALLY_TRUE,
    "outdated": TemporalStatus.OUTDATED,
    "superseded": TemporalStatus.SUPERSEDED,
    "currently_false": TemporalStatus.CURRENTLY_FALSE,
    "contradicted": TemporalStatus.CONTRADICTED,
    "conflicting": TemporalStatus.CONFLICTING,
    "unknown": TemporalStatus.UNKNOWN,
    # Convenience aliases
    "unchanged": TemporalStatus.CURRENTLY_TRUE,
    "deprecated": TemporalStatus.OUTDATED,
    "removed": TemporalStatus.CURRENTLY_FALSE,
}

# Statuses considered "stale"
STALE_STATUSES = {
    TemporalStatus.HISTORICALLY_TRUE,
    TemporalStatus.OUTDATED,
    TemporalStatus.SUPERSEDED,
    TemporalStatus.CURRENTLY_FALSE,
    TemporalStatus.CONTRADICTED,
}


class EvaluationService:
    """Evaluation benchmark runner and metrics computation.
    
    Loads claims from evaluation/claims.jsonl, compares predictions
    against ground truth, and computes research metrics.
    """

    def __init__(self, dataset_path: Optional[str] = None):
        self.dataset_path = dataset_path or self._default_dataset_path()

    def _default_dataset_path(self) -> str:
        """Default path to the evaluation dataset."""
        return str(Path(__file__).parent.parent.parent.parent / "evaluation" / "claims.jsonl")

    def load_dataset(self) -> List[EvaluationClaim]:
        """Load evaluation claims from JSONL file."""
        if not os.path.exists(self.dataset_path):
            logger.warning(f"Dataset not found: {self.dataset_path}")
            return []

        claims = []
        with open(self.dataset_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    claims.append(EvaluationClaim(**data))
                except Exception as e:
                    logger.warning(f"Failed to parse claim: {e}")
                    continue

        logger.info(f"Loaded {len(claims)} evaluation claims")
        return claims

    def compute_metrics(
        self,
        results: List[EvaluationResult],
        ground_truth_claims: Optional[List[EvaluationClaim]] = None,
    ) -> EvaluationMetrics:
        """Compute all evaluation metrics from prediction results.
        
        Args:
            results: List of evaluation results with predictions.
            ground_truth_claims: Optional original claims for domain breakdown.
            
        Returns:
            EvaluationMetrics with all computed metrics.
        """
        if not results:
            return EvaluationMetrics()

        total = len(results)
        correct = sum(1 for r in results if r.correct)
        time_sensitive = sum(
            1 for r in results
            if r.ground_truth_status not in ("currently_true", "unchanged", "unknown")
            or r.predicted_status != TemporalStatus.CURRENTLY_TRUE
        )

        # Temporal status accuracy
        status_accuracy = correct / total if total > 0 else None

        # Temporal Detection Recall (TDR)
        # detected stale claims / actual stale claims
        actual_stale = [
            r for r in results
            if self._is_stale_ground_truth(r.ground_truth_status)
        ]
        detected_stale = [
            r for r in actual_stale
            if r.predicted_status in STALE_STATUSES
        ]
        tdr = len(detected_stale) / len(actual_stale) if actual_stale else None

        # Stale Claim Rate (SCR)
        # temporally invalid / total time-sensitive
        time_sensitive_results = [
            r for r in results
            if self._is_time_sensitive_ground_truth(r.ground_truth_status)
        ]
        stale_of_sensitive = [
            r for r in time_sensitive_results
            if self._is_stale_ground_truth(r.ground_truth_status)
        ]
        scr = len(stale_of_sensitive) / len(time_sensitive_results) if time_sensitive_results else None

        # False Freshness Rate (FFR)
        # predicted fresh but actually stale
        false_fresh = [
            r for r in results
            if r.predicted_status == TemporalStatus.CURRENTLY_TRUE
            and self._is_stale_ground_truth(r.ground_truth_status)
        ]
        ffr = len(false_fresh) / total if total > 0 else None

        # False Staleness Rate
        # predicted stale but actually fresh
        false_stale = [
            r for r in results
            if r.predicted_status in STALE_STATUSES
            and not self._is_stale_ground_truth(r.ground_truth_status)
        ]
        fsr = len(false_stale) / total if total > 0 else None

        # Freshness Estimation Error (MAE)
        # Would need ground truth freshness scores — mark as None if unavailable
        freshness_error = None

        # Confusion matrix
        cm = self._build_confusion_matrix(results)

        # Domain breakdown
        domain_breakdown = None
        if ground_truth_claims:
            domain_breakdown = self._compute_domain_breakdown(results, ground_truth_claims)

        return EvaluationMetrics(
            total_claims=total,
            time_sensitive_claims=len(time_sensitive_results),
            verified_claims=sum(1 for r in results if r.predicted_status != TemporalStatus.UNKNOWN),
            drift_detected=sum(
                1 for r in results if r.drift_severity_predicted
                and r.drift_severity_predicted != DriftSeverity.NO_DRIFT
            ),
            temporal_status_accuracy=round(status_accuracy, 4) if status_accuracy is not None else None,
            temporal_detection_recall=round(tdr, 4) if tdr is not None else None,
            stale_claim_rate=round(scr, 4) if scr is not None else None,
            false_freshness_rate=round(ffr, 4) if ffr is not None else None,
            false_staleness_rate=round(fsr, 4) if fsr is not None else None,
            freshness_estimation_error=freshness_error,
            confusion_matrix=cm,
            domain_breakdown=domain_breakdown,
        )

    def compare_prediction(
        self,
        predicted_status: TemporalStatus,
        ground_truth_status: str,
        predicted_freshness: int = 50,
        predicted_risk: Optional[TemporalRisk] = None,
        predicted_drift: Optional[DriftSeverity] = None,
        claim_id: str = "",
    ) -> EvaluationResult:
        """Compare a single prediction against ground truth."""
        gt_mapped = GROUND_TRUTH_TO_STATUS.get(
            ground_truth_status.lower(),
            TemporalStatus.UNKNOWN,
        )
        correct = predicted_status == gt_mapped

        return EvaluationResult(
            claim_id=claim_id,
            predicted_status=predicted_status,
            ground_truth_status=ground_truth_status,
            predicted_freshness=predicted_freshness,
            correct=correct,
            temporal_risk_predicted=predicted_risk,
            drift_severity_predicted=predicted_drift,
        )

    def create_experiment_record(
        self,
        metrics: EvaluationMetrics,
        model: str,
        dataset_version: str = "1.0",
        model_version: Optional[str] = None,
        reference_date: Optional[str] = None,
    ) -> ExperimentRecord:
        """Create an experiment record for persistence."""
        return ExperimentRecord(
            experiment_id=str(uuid.uuid4()),
            timestamp=datetime.now(timezone.utc),
            dataset_version=dataset_version,
            model=model,
            model_version=model_version,
            reference_date=reference_date,
            claims_count=metrics.total_claims,
            correct_predictions=sum(
                1 for v in (metrics.confusion_matrix or {}).values()
                for k2, count in v.items()
                if k2 == v  # diagonal
            ),
            incorrect_predictions=0,
            metrics=metrics,
        )

    def export_results(
        self,
        results: List[EvaluationResult],
        metrics: EvaluationMetrics,
        output_path: str,
        format: str = "json",
    ) -> str:
        """Export evaluation results to file.
        
        Args:
            results: List of evaluation results.
            metrics: Computed metrics.
            output_path: Path to write output.
            format: "json" or "csv".
            
        Returns:
            Path to the output file.
        """
        if format == "csv":
            return self._export_csv(results, output_path)
        else:
            return self._export_json(results, metrics, output_path)

    def _export_json(self, results, metrics, output_path) -> str:
        """Export as JSON."""
        data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "metrics": metrics.model_dump(),
            "results": [r.model_dump() for r in results],
        }
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, default=str)
        return output_path

    def _export_csv(self, results, output_path) -> str:
        """Export results as CSV."""
        import csv
        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                "claim_id", "predicted_status", "ground_truth_status",
                "predicted_freshness", "correct",
                "temporal_risk_predicted", "drift_severity_predicted",
            ])
            for r in results:
                writer.writerow([
                    r.claim_id, r.predicted_status.value, r.ground_truth_status,
                    r.predicted_freshness, r.correct,
                    r.temporal_risk_predicted.value if r.temporal_risk_predicted else "",
                    r.drift_severity_predicted.value if r.drift_severity_predicted else "",
                ])
        return output_path

    def _is_stale_ground_truth(self, status: str) -> bool:
        """Check if ground truth status indicates staleness."""
        return status.lower() in (
            "historically_true", "outdated", "superseded",
            "currently_false", "contradicted", "deprecated", "removed",
        )

    def _is_time_sensitive_ground_truth(self, status: str) -> bool:
        """Check if ground truth indicates time-sensitivity."""
        return status.lower() not in ("currently_true", "unchanged", "unknown")

    def _build_confusion_matrix(
        self, results: List[EvaluationResult]
    ) -> Dict[str, Dict[str, int]]:
        """Build confusion matrix from results."""
        statuses = [s.value for s in TemporalStatus]
        matrix = {s: {s2: 0 for s2 in statuses} for s in statuses}

        for r in results:
            gt = GROUND_TRUTH_TO_STATUS.get(
                r.ground_truth_status.lower(), TemporalStatus.UNKNOWN
            ).value
            pred = r.predicted_status.value
            if gt in matrix and pred in matrix[gt]:
                matrix[gt][pred] += 1

        return matrix

    def _compute_domain_breakdown(
        self,
        results: List[EvaluationResult],
        claims: List[EvaluationClaim],
    ) -> Dict[str, Dict[str, Any]]:
        """Compute per-domain metrics."""
        claim_domains = {c.claim_id: c.domain for c in claims}
        domain_results = defaultdict(list)

        for r in results:
            domain = claim_domains.get(r.claim_id, "unknown")
            domain_results[domain].append(r)

        breakdown = {}
        for domain, dr in domain_results.items():
            correct = sum(1 for r in dr if r.correct)
            total = len(dr)
            breakdown[domain] = {
                "total": total,
                "correct": correct,
                "accuracy": round(correct / total, 4) if total > 0 else None,
            }

        return breakdown
