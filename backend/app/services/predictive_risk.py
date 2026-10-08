"""Predictive Temporal Risk — estimates future drift risk and verification intervals.

Uses signals like historical update frequency, domain volatility, claim type,
and deprecation patterns to predict whether knowledge will drift.

IMPORTANT: These are engineering estimates, NOT guaranteed predictions.
The architecture supports learning/calibrating these values from data.

v0.3: Predictive risk analysis service.
"""

from typing import Dict, Optional, Any

from app.core.logging import get_logger
from app.models.schemas import (
    Claim, DomainVolatility, DriftSeverity, PredictiveRisk,
    TemporalRisk, TemporalSensitivityLevel, TemporalStatus,
    VerificationInterval, VerificationIntervalCategory,
)

logger = get_logger("predictive_risk")

# ──── Configurable Defaults ────
# These are engineering defaults. They are NOT scientifically learned values.
# The architecture supports replacing these with learned/calibrated values.

VOLATILITY_TO_RISK = {
    DomainVolatility.VERY_HIGH: TemporalRisk.CRITICAL,
    DomainVolatility.HIGH: TemporalRisk.HIGH,
    DomainVolatility.MEDIUM: TemporalRisk.MEDIUM,
    DomainVolatility.LOW: TemporalRisk.LOW,
    DomainVolatility.VERY_LOW: TemporalRisk.LOW,
}

RISK_TO_INTERVAL = {
    TemporalRisk.CRITICAL: VerificationIntervalCategory.VERY_SHORT,
    TemporalRisk.HIGH: VerificationIntervalCategory.SHORT,
    TemporalRisk.MEDIUM: VerificationIntervalCategory.MODERATE,
    TemporalRisk.LOW: VerificationIntervalCategory.LONG,
}

# Claim types that tend to change frequently
HIGH_VOLATILITY_TYPES = {
    "software_version", "pricing", "product_spec", "statistic",
    "cloud_service", "api_status", "regulation",
}

MEDIUM_VOLATILITY_TYPES = {
    "release_date", "company_info", "technical_spec", "feature_description",
}


class PredictiveRiskEstimator:
    """Estimates future temporal drift risk and verification intervals.
    
    This is a heuristic estimator. Architecture supports learned models.
    """

    def estimate(
        self,
        claim: Claim,
        domain_volatility: Optional[DomainVolatility] = None,
    ) -> PredictiveRisk:
        """Estimate predictive temporal risk for a claim.
        
        Args:
            claim: A claim with analysis results populated.
            domain_volatility: Optional pre-computed domain volatility.
            
        Returns:
            PredictiveRisk with knowledge volatility, expected drift risk,
            and recommended verification interval.
        """
        signals: Dict[str, Any] = {}

        # Signal 1: Domain volatility
        vol = domain_volatility or DomainVolatility.MEDIUM
        signals["domain_volatility"] = vol.value

        # Signal 2: Claim type volatility
        type_risk = self._claim_type_risk(claim.claim_type)
        signals["claim_type_risk"] = type_risk.value

        # Signal 3: Current temporal status
        status_risk = self._status_risk(claim.temporal_status)
        signals["status_risk"] = status_risk.value

        # Signal 4: Temporal sensitivity
        sensitivity_risk = TemporalRisk.MEDIUM
        if claim.temporal_sensitivity:
            sensitivity_map = {
                TemporalSensitivityLevel.STATIC: TemporalRisk.LOW,
                TemporalSensitivityLevel.LOW: TemporalRisk.LOW,
                TemporalSensitivityLevel.MEDIUM: TemporalRisk.MEDIUM,
                TemporalSensitivityLevel.HIGH: TemporalRisk.HIGH,
            }
            sensitivity_risk = sensitivity_map.get(
                claim.temporal_sensitivity.level, TemporalRisk.MEDIUM
            )
        signals["sensitivity_risk"] = sensitivity_risk.value

        # Signal 5: Current drift status
        drift_risk = TemporalRisk.MEDIUM
        if claim.drift_analysis:
            drift_map = {
                DriftSeverity.NO_DRIFT: TemporalRisk.LOW,
                DriftSeverity.MINOR_DRIFT: TemporalRisk.MEDIUM,
                DriftSeverity.SIGNIFICANT_DRIFT: TemporalRisk.HIGH,
                DriftSeverity.CRITICAL_DRIFT: TemporalRisk.CRITICAL,
                DriftSeverity.UNKNOWN: TemporalRisk.MEDIUM,
            }
            drift_risk = drift_map.get(claim.drift_analysis.severity, TemporalRisk.MEDIUM)
        signals["drift_risk"] = drift_risk.value

        # Aggregate: worst-case across signals
        all_risks = [
            VOLATILITY_TO_RISK.get(vol, TemporalRisk.MEDIUM),
            type_risk,
            status_risk,
            sensitivity_risk,
            drift_risk,
        ]
        expected_risk = self._aggregate_risk(all_risks)

        # Determine verification interval
        interval = self._compute_interval(expected_risk, vol)

        # Build reason
        reason = self._build_reason(expected_risk, vol, signals)

        return PredictiveRisk(
            knowledge_volatility=vol,
            expected_drift_risk=expected_risk,
            recommended_interval=interval,
            signals=signals,
        )

    def _claim_type_risk(self, claim_type: str) -> TemporalRisk:
        """Assess risk from claim type."""
        if claim_type in HIGH_VOLATILITY_TYPES:
            return TemporalRisk.HIGH
        elif claim_type in MEDIUM_VOLATILITY_TYPES:
            return TemporalRisk.MEDIUM
        else:
            return TemporalRisk.LOW

    def _status_risk(self, status: TemporalStatus) -> TemporalRisk:
        """Assess future risk from current temporal status."""
        # If already drifted, high risk of further drift
        mapping = {
            TemporalStatus.CURRENTLY_TRUE: TemporalRisk.LOW,
            TemporalStatus.HISTORICALLY_TRUE: TemporalRisk.HIGH,
            TemporalStatus.OUTDATED: TemporalRisk.HIGH,
            TemporalStatus.SUPERSEDED: TemporalRisk.HIGH,
            TemporalStatus.CURRENTLY_FALSE: TemporalRisk.CRITICAL,
            TemporalStatus.CONTRADICTED: TemporalRisk.CRITICAL,
            TemporalStatus.CONFLICTING: TemporalRisk.HIGH,
            TemporalStatus.UNKNOWN: TemporalRisk.MEDIUM,
        }
        return mapping.get(status, TemporalRisk.MEDIUM)

    def _aggregate_risk(self, risks: list) -> TemporalRisk:
        """Take the worst risk level."""
        rank = {
            TemporalRisk.LOW: 0,
            TemporalRisk.MEDIUM: 1,
            TemporalRisk.HIGH: 2,
            TemporalRisk.CRITICAL: 3,
        }
        return max(risks, key=lambda r: rank.get(r, 0))

    def _compute_interval(
        self,
        risk: TemporalRisk,
        volatility: DomainVolatility,
    ) -> VerificationInterval:
        """Compute recommended verification interval."""
        category = RISK_TO_INTERVAL.get(risk, VerificationIntervalCategory.MODERATE)

        reasons = {
            VerificationIntervalCategory.VERY_SHORT: (
                f"High risk of temporal drift in {volatility.value} volatility domain. "
                "Frequent verification recommended."
            ),
            VerificationIntervalCategory.SHORT: (
                f"Moderate-to-high risk of drift. Regular verification recommended."
            ),
            VerificationIntervalCategory.MODERATE: (
                f"Moderate risk. Periodic verification should be sufficient."
            ),
            VerificationIntervalCategory.LONG: (
                f"Low risk domain. Infrequent verification is acceptable."
            ),
            VerificationIntervalCategory.VERY_LONG: (
                f"Very stable knowledge. Verification rarely needed."
            ),
        }

        return VerificationInterval(
            category=category,
            reason=reasons.get(category, "Verification interval based on risk assessment."),
            configurable=True,
        )

    def _build_reason(self, risk, volatility, signals) -> str:
        """Build human-readable explanation."""
        return (
            f"[ESTIMATE] Expected drift risk: {risk.value}. "
            f"Domain volatility: {volatility.value}. "
            f"Based on {len(signals)} signal components."
        )
