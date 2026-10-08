"""Freshness Scorer — computes MVP heuristic freshness score and temporal risk.

IMPORTANT: This score is an MVP heuristic and should NOT be treated as a
scientifically validated probability or metric.

v0.2: Added source credibility, domain volatility, and temporal conflict signals.
These are separate, transparent signal components.
"""

from typing import Dict, List, Optional, Any

from app.core.logging import get_logger
from app.models.schemas import (
    Claim, DomainVolatility, Freshness, TemporalRisk,
    TemporalSensitivityLevel, TemporalStatus, VerificationStatus,
)

logger = get_logger("freshness_scorer")


class FreshnessScorer:
    """Computes MVP heuristic freshness score for verified claims.
    
    The score combines:
    - Verification status (supported/contradicted/uncertain)
    - Temporal sensitivity level
    - Evidence agreement
    - Source count
    - v0.2: Source credibility (average across evidence)
    - v0.2: Domain volatility (how fast the domain changes)
    - v0.2: Temporal status (from conflict detection)
    
    This is clearly labeled as an MVP heuristic, not a calibrated metric.
    """

    # Weight configuration for the heuristic
    VERIFICATION_SCORES = {
        VerificationStatus.SUPPORTED: 85,
        VerificationStatus.UNCERTAIN: 50,
        VerificationStatus.POTENTIALLY_OUTDATED: 30,
        VerificationStatus.CONTRADICTED: 10,
        VerificationStatus.UNVERIFIED: 40,
    }

    SENSITIVITY_PENALTY = {
        TemporalSensitivityLevel.STATIC: 0,
        TemporalSensitivityLevel.LOW: 5,
        TemporalSensitivityLevel.MEDIUM: 15,
        TemporalSensitivityLevel.HIGH: 25,
    }

    # v0.2: Temporal status adjustments
    TEMPORAL_STATUS_ADJ = {
        TemporalStatus.CURRENTLY_TRUE: 10,
        TemporalStatus.HISTORICALLY_TRUE: -5,
        TemporalStatus.OUTDATED: -25,
        TemporalStatus.SUPERSEDED: -30,
        TemporalStatus.CURRENTLY_FALSE: -40,
        TemporalStatus.CONTRADICTED: -35,
        TemporalStatus.CONFLICTING: -15,
        TemporalStatus.UNKNOWN: 0,
    }

    def score_claim(
        self,
        claim: Claim,
        domain_volatility: Optional[DomainVolatility] = None,
    ) -> Freshness:
        """Compute freshness score for a single claim.
        
        Args:
            claim: A claim with verification and temporal_sensitivity populated.
            domain_volatility: Optional domain volatility estimate.
            
        Returns:
            Freshness object with score (0-100), risk level, reason, and formal signals.
        """
        # Formal model components (v0.3)
        raw_signals: Dict[str, float] = {}
        weights: Dict[str, float] = {
            "verification_status": 0.40,
            "temporal_status": 0.30,
            "source_credibility": 0.15,
            "evidence_agreement": 0.10,
            "domain_volatility": 0.05,
        }

        # Signal 1: Verification status (0.0 - 1.0)
        v_score = 0.5
        if claim.verification:
            mapping = {
                VerificationStatus.SUPPORTED: 1.0,
                VerificationStatus.UNCERTAIN: 0.5,
                VerificationStatus.POTENTIALLY_OUTDATED: 0.3,
                VerificationStatus.CONTRADICTED: 0.1,
                VerificationStatus.UNVERIFIED: 0.4,
            }
            v_score = mapping.get(claim.verification.status, 0.5)
            # Adjust slightly by confidence
            v_score = min(1.0, max(0.0, v_score * (0.8 + 0.4 * claim.verification.confidence)))
        raw_signals["verification_status"] = round(v_score, 3)

        # Signal 2: Temporal status (0.0 - 1.0)
        t_score = 0.5
        t_mapping = {
            TemporalStatus.CURRENTLY_TRUE: 1.0,
            TemporalStatus.HISTORICALLY_TRUE: 0.4,
            TemporalStatus.OUTDATED: 0.2,
            TemporalStatus.SUPERSEDED: 0.1,
            TemporalStatus.CURRENTLY_FALSE: 0.0,
            TemporalStatus.CONTRADICTED: 0.0,
            TemporalStatus.CONFLICTING: 0.3,
            TemporalStatus.UNKNOWN: 0.5,
        }
        t_score = t_mapping.get(claim.temporal_status, 0.5)
        raw_signals["temporal_status"] = round(t_score, 3)

        # Signal 3: Source credibility (0.0 - 1.0)
        cred_score = 0.5
        credible_scores = [e.credibility_score for e in claim.evidence if e.credibility_score is not None]
        if credible_scores:
            cred_score = sum(credible_scores) / len(credible_scores)
        raw_signals["source_credibility"] = round(cred_score, 3)

        # Signal 4: Evidence agreement (0.0 - 1.0)
        evidence_count = len(claim.evidence)
        if evidence_count == 0:
            agr_score = 0.0
        elif evidence_count == 1:
            agr_score = 0.5
        else:
            agr_score = 0.8 if claim.verification and claim.verification.status == VerificationStatus.SUPPORTED else 0.4
        raw_signals["evidence_agreement"] = round(agr_score, 3)

        # Signal 5: Domain volatility (0.0 - 1.0)
        vol = domain_volatility or DomainVolatility.MEDIUM
        vol_mapping = {
            DomainVolatility.VERY_LOW: 1.0,
            DomainVolatility.LOW: 0.8,
            DomainVolatility.MEDIUM: 0.5,
            DomainVolatility.HIGH: 0.3,
            DomainVolatility.VERY_HIGH: 0.1,
        }
        vol_score = vol_mapping.get(vol, 0.5)
        # Only apply volatility penalty heavily if not confirmed currently true
        if claim.temporal_status == TemporalStatus.CURRENTLY_TRUE:
            vol_score = max(vol_score, 0.8)
        raw_signals["domain_volatility"] = round(vol_score, 3)

        # Compute formal weighted score
        final_score = sum(raw_signals[k] * weights[k] for k in weights)
        
        # Scale to 0-100
        score = int(final_score * 100)
        score = max(0, min(100, score))

        # Static facts that are confirmed currently true do not decay over time
        if claim.temporal_sensitivity and claim.temporal_sensitivity.level == TemporalSensitivityLevel.STATIC:
            if claim.temporal_status == TemporalStatus.CURRENTLY_TRUE:
                score = max(score, 95)

        # Determine risk level
        risk = self._score_to_risk(score, claim)

        # Build reason
        reason = self._build_reason(claim, score)

        logger.info(f"Claim {claim.claim_id}: freshness={score}, risk={risk}")

        return Freshness(
            score=score, 
            risk=risk, 
            reason=reason, 
            signals=raw_signals, # MVP backward compatibility
            raw_signals=raw_signals,
            weights=weights
        )

    def score_overall(self, claims: List[Claim]) -> tuple:
        """Compute overall freshness and risk across all claims.
        
        Returns:
            Tuple of (overall_freshness: int, overall_risk: TemporalRisk, overall_confidence: float)
        """
        if not claims:
            return 50, TemporalRisk.MEDIUM, 0.5

        scores = []
        confidences = []
        risks = []

        for claim in claims:
            if claim.freshness:
                scores.append(claim.freshness.score)
                risks.append(claim.freshness.risk)
            if claim.verification:
                confidences.append(claim.verification.confidence)

        if not scores:
            return 50, TemporalRisk.MEDIUM, 0.5

        # Overall freshness: weighted toward worst score (conservative)
        avg_score = sum(scores) / len(scores)
        min_score = min(scores)
        overall_freshness = int(avg_score * 0.6 + min_score * 0.4)
        overall_freshness = max(0, min(100, overall_freshness))

        # Overall confidence: average
        overall_confidence = sum(confidences) / len(confidences) if confidences else 0.5
        overall_confidence = round(overall_confidence, 2)

        # Overall risk: worst risk among claims
        risk_order = [TemporalRisk.LOW, TemporalRisk.MEDIUM, TemporalRisk.HIGH, TemporalRisk.CRITICAL]
        overall_risk = TemporalRisk.LOW
        for r in risks:
            if risk_order.index(r) > risk_order.index(overall_risk):
                overall_risk = r

        return overall_freshness, overall_risk, overall_confidence

    def _score_to_risk(self, score: int, claim: Claim) -> TemporalRisk:
        """Map freshness score to temporal risk level."""
        # High temporal sensitivity with low score = critical
        is_high_sensitivity = (
            claim.temporal_sensitivity
            and claim.temporal_sensitivity.level == TemporalSensitivityLevel.HIGH
        )

        if score >= 75:
            return TemporalRisk.LOW
        elif score >= 50:
            return TemporalRisk.HIGH if is_high_sensitivity else TemporalRisk.MEDIUM
        elif score >= 25:
            return TemporalRisk.CRITICAL if is_high_sensitivity else TemporalRisk.HIGH
        else:
            return TemporalRisk.CRITICAL

    def _build_reason(self, claim: Claim, score: int) -> str:
        """Build a human-readable reason for the freshness score."""
        parts = []

        if claim.verification:
            status = claim.verification.status.value
            if status == "SUPPORTED":
                parts.append("Current evidence supports this claim")
            elif status == "CONTRADICTED":
                parts.append("Current evidence contradicts this claim")
            elif status == "POTENTIALLY_OUTDATED":
                parts.append("Evidence suggests this information may no longer be current")
            elif status == "UNVERIFIED":
                parts.append("Unable to verify this claim against current sources")
            else:
                parts.append("Verification was inconclusive")

        # v0.2: Include temporal status context
        if claim.temporal_status not in (TemporalStatus.UNKNOWN, None):
            status_labels = {
                TemporalStatus.CURRENTLY_TRUE: "confirmed as currently true",
                TemporalStatus.HISTORICALLY_TRUE: "was historically true but may have changed",
                TemporalStatus.OUTDATED: "appears to be outdated",
                TemporalStatus.SUPERSEDED: "has been superseded by newer information",
                TemporalStatus.CURRENTLY_FALSE: "is currently false",
                TemporalStatus.CONTRADICTED: "is contradicted by current evidence",
                TemporalStatus.CONFLICTING: "has conflicting evidence",
            }
            label = status_labels.get(claim.temporal_status)
            if label:
                parts.append(f"temporal analysis: {label}")

        if claim.temporal_sensitivity:
            level = claim.temporal_sensitivity.level.value
            if level == "HIGH":
                parts.append("this type of information changes frequently")
            elif level == "STATIC":
                parts.append("this is generally stable information")

        evidence_count = len(claim.evidence)
        if evidence_count == 0:
            parts.append("no supporting evidence was found")
        elif evidence_count >= 2:
            parts.append(f"based on {evidence_count} sources")

        reason = "; ".join(parts) + "."
        return f"[MVP Heuristic] {reason}" if parts else "[MVP Heuristic] Score based on available signals."
