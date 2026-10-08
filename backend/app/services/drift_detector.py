"""Knowledge Drift Detector — detects temporal knowledge drift in claims.

Analyzes multiple signals to determine whether knowledge has drifted:
- State changes (supported → contradicted)
- Version supersession
- Temporal event sequences (released → deprecated → removed)
- Source agreement/disagreement
- Evidence recency vs claim age

v0.3: Dedicated drift analysis service.
"""

from datetime import datetime, timezone
from typing import Dict, List, Optional, Any, Tuple

from app.core.logging import get_logger
from app.models.schemas import (
    Claim, DriftAnalysis, DriftSeverity, EvidenceItem,
    TemporalEvent, TemporalEventType, TemporalRisk, TemporalStatus,
    VerificationStatus, WhatChanged,
)

logger = get_logger("drift_detector")

# Transition patterns that indicate drift
DRIFT_TRANSITIONS = {
    (TemporalEventType.RELEASED, TemporalEventType.DEPRECATED): DriftSeverity.SIGNIFICANT_DRIFT,
    (TemporalEventType.RELEASED, TemporalEventType.REMOVED): DriftSeverity.CRITICAL_DRIFT,
    (TemporalEventType.DEPRECATED, TemporalEventType.REMOVED): DriftSeverity.CRITICAL_DRIFT,
    (TemporalEventType.INTRODUCED, TemporalEventType.DEPRECATED): DriftSeverity.SIGNIFICANT_DRIFT,
    (TemporalEventType.INTRODUCED, TemporalEventType.REMOVED): DriftSeverity.CRITICAL_DRIFT,
    (TemporalEventType.RELEASED, TemporalEventType.SUPERSEDED): DriftSeverity.SIGNIFICANT_DRIFT,
    (TemporalEventType.APPROVED, TemporalEventType.EXPIRED): DriftSeverity.SIGNIFICANT_DRIFT,
    (TemporalEventType.BECAME_EFFECTIVE, TemporalEventType.AMENDED): DriftSeverity.MINOR_DRIFT,
    (TemporalEventType.RELEASED, TemporalEventType.UPDATED): DriftSeverity.MINOR_DRIFT,
}


class KnowledgeDriftDetector:
    """Detects and classifies temporal knowledge drift in verified claims.
    
    This is an engineering heuristic, NOT a scientifically validated classifier.
    The architecture supports future ML-based or learned classifiers.
    """

    def analyze(
        self,
        claim: Claim,
        temporal_events: Optional[List[TemporalEvent]] = None,
    ) -> DriftAnalysis:
        """Analyze a claim for knowledge drift.
        
        Args:
            claim: A claim with verification, temporal_status, and evidence populated.
            temporal_events: Extracted temporal events from evidence.
            
        Returns:
            DriftAnalysis with severity, description, and provenance.
        """
        signals: Dict[str, Any] = {}
        severity_votes: List[DriftSeverity] = []

        # Signal 1: Temporal status
        status_severity = self._assess_status_drift(claim)
        severity_votes.append(status_severity)
        signals["status_signal"] = {
            "temporal_status": claim.temporal_status.value,
            "severity": status_severity.value,
        }

        # Signal 2: Verification result
        if claim.verification:
            verification_severity = self._assess_verification_drift(claim)
            severity_votes.append(verification_severity)
            signals["verification_signal"] = {
                "status": claim.verification.status.value,
                "confidence": claim.verification.confidence,
                "severity": verification_severity.value,
            }

        # Signal 3: Temporal event transitions
        previous_state = None
        current_state = None
        transition_events = temporal_events or claim.temporal_events or []

        if transition_events:
            transition_severity, prev, curr = self._assess_event_transitions(transition_events)
            severity_votes.append(transition_severity)
            previous_state = prev
            current_state = curr
            signals["transition_signal"] = {
                "events_count": len(transition_events),
                "event_types": [e.event_type.value for e in transition_events],
                "severity": transition_severity.value,
            }

        # Signal 4: Freshness score
        if claim.freshness:
            freshness_severity = self._assess_freshness_drift(claim.freshness.score)
            severity_votes.append(freshness_severity)
            signals["freshness_signal"] = {
                "score": claim.freshness.score,
                "severity": freshness_severity.value,
            }

        # Signal 5: Source agreement
        if claim.evidence:
            agreement_severity = self._assess_source_agreement(claim)
            severity_votes.append(agreement_severity)
            signals["agreement_signal"] = {
                "evidence_count": len(claim.evidence),
                "severity": agreement_severity.value,
            }

        # Aggregate: take the worst severity
        final_severity = self._aggregate_severity(severity_votes)

        # Compute drift score (0-1)
        drift_score = self._compute_drift_score(final_severity, signals)

        # Build description
        description = self._build_description(claim, final_severity, signals)

        return DriftAnalysis(
            severity=final_severity,
            drift_score=drift_score,
            description=description,
            previous_state=previous_state,
            current_state=current_state,
            transition_events=transition_events,
            signals=signals,
        )

    def generate_what_changed(
        self,
        claim: Claim,
        drift: DriftAnalysis,
    ) -> Optional[WhatChanged]:
        """Generate a what-changed explanation for a claim with drift.
        
        Only generates for claims with MINOR_DRIFT or higher.
        """
        if drift.severity in (DriftSeverity.NO_DRIFT, DriftSeverity.UNKNOWN):
            return None

        # Build evidence summary
        evidence_summary = ""
        if claim.evidence:
            snippets = [f"- {e.source}: {e.snippet[:150]}" for e in claim.evidence[:3]]
            evidence_summary = "\n".join(snippets)

        # Determine historical truth
        historical = None
        if drift.previous_state:
            historical = drift.previous_state
        elif claim.temporal_status in (TemporalStatus.HISTORICALLY_TRUE, TemporalStatus.OUTDATED):
            historical = f"Previously: {claim.text}"

        # Determine current state
        current = drift.current_state or ""
        if not current and claim.verification:
            if claim.verification.status == VerificationStatus.CONTRADICTED:
                current = f"Contradicted: {claim.verification.reasoning}"
            elif claim.verification.status == VerificationStatus.POTENTIALLY_OUTDATED:
                current = f"Potentially outdated: {claim.verification.reasoning}"

        # Change description
        change_desc = drift.description

        # Dates
        change_date = None
        last_valid = None
        for event in drift.transition_events:
            if event.event_date_text:
                if event.event_type in (TemporalEventType.DEPRECATED, TemporalEventType.REMOVED,
                                         TemporalEventType.SUPERSEDED, TemporalEventType.CHANGED):
                    change_date = event.event_date_text
                elif event.event_type == TemporalEventType.RELEASED:
                    last_valid = event.event_date_text

        # Recommended action
        if drift.severity == DriftSeverity.CRITICAL_DRIFT:
            action = "Verify immediately against current official documentation."
        elif drift.severity == DriftSeverity.SIGNIFICANT_DRIFT:
            action = "Verify against current official sources before relying on this information."
        else:
            action = "Consider checking for updates from official sources."

        return WhatChanged(
            original_claim=claim.text,
            historical_truth=historical,
            last_valid_date=last_valid,
            change_detected=change_desc,
            change_date=change_date,
            current_state=current,
            evidence_summary=evidence_summary,
            freshness_score=claim.freshness.score if claim.freshness else 0,
            recommended_action=action,
        )

    def _assess_status_drift(self, claim: Claim) -> DriftSeverity:
        """Assess drift from temporal status."""
        mapping = {
            TemporalStatus.CURRENTLY_TRUE: DriftSeverity.NO_DRIFT,
            TemporalStatus.HISTORICALLY_TRUE: DriftSeverity.SIGNIFICANT_DRIFT,
            TemporalStatus.OUTDATED: DriftSeverity.SIGNIFICANT_DRIFT,
            TemporalStatus.SUPERSEDED: DriftSeverity.SIGNIFICANT_DRIFT,
            TemporalStatus.CURRENTLY_FALSE: DriftSeverity.CRITICAL_DRIFT,
            TemporalStatus.CONTRADICTED: DriftSeverity.CRITICAL_DRIFT,
            TemporalStatus.CONFLICTING: DriftSeverity.MINOR_DRIFT,
            TemporalStatus.UNKNOWN: DriftSeverity.UNKNOWN,
        }
        return mapping.get(claim.temporal_status, DriftSeverity.UNKNOWN)

    def _assess_verification_drift(self, claim: Claim) -> DriftSeverity:
        """Assess drift from verification result."""
        if not claim.verification:
            return DriftSeverity.UNKNOWN
        mapping = {
            VerificationStatus.SUPPORTED: DriftSeverity.NO_DRIFT,
            VerificationStatus.CONTRADICTED: DriftSeverity.CRITICAL_DRIFT,
            VerificationStatus.POTENTIALLY_OUTDATED: DriftSeverity.SIGNIFICANT_DRIFT,
            VerificationStatus.UNCERTAIN: DriftSeverity.MINOR_DRIFT,
            VerificationStatus.UNVERIFIED: DriftSeverity.UNKNOWN,
        }
        return mapping.get(claim.verification.status, DriftSeverity.UNKNOWN)

    def _assess_event_transitions(
        self, events: List[TemporalEvent]
    ) -> Tuple[DriftSeverity, Optional[str], Optional[str]]:
        """Assess drift from temporal event transitions."""
        if not events:
            return DriftSeverity.UNKNOWN, None, None

        # Sort by confidence, take highest confidence events
        sorted_events = sorted(events, key=lambda e: e.confidence, reverse=True)

        previous_state = None
        current_state = None
        worst_severity = DriftSeverity.NO_DRIFT

        # Check all pairs for known transition patterns
        for i in range(len(sorted_events)):
            for j in range(i + 1, len(sorted_events)):
                pair = (sorted_events[i].event_type, sorted_events[j].event_type)
                reverse_pair = (sorted_events[j].event_type, sorted_events[i].event_type)

                for check_pair in [pair, reverse_pair]:
                    if check_pair in DRIFT_TRANSITIONS:
                        sev = DRIFT_TRANSITIONS[check_pair]
                        if self._severity_rank(sev) > self._severity_rank(worst_severity):
                            worst_severity = sev
                            previous_state = check_pair[0].value
                            current_state = check_pair[1].value

        # Single event drift detection
        if worst_severity == DriftSeverity.NO_DRIFT:
            for event in sorted_events:
                if event.event_type in (TemporalEventType.DEPRECATED, TemporalEventType.DISCONTINUED):
                    worst_severity = DriftSeverity.SIGNIFICANT_DRIFT
                    current_state = event.event_type.value
                    break
                elif event.event_type == TemporalEventType.REMOVED:
                    worst_severity = DriftSeverity.CRITICAL_DRIFT
                    current_state = event.event_type.value
                    break
                elif event.event_type in (TemporalEventType.SUPERSEDED, TemporalEventType.REPLACED):
                    worst_severity = DriftSeverity.SIGNIFICANT_DRIFT
                    current_state = f"{event.event_type.value}: {event.object_value or 'unknown'}"
                    break

        return worst_severity, previous_state, current_state

    def _assess_freshness_drift(self, score: int) -> DriftSeverity:
        """Assess drift from freshness score."""
        if score >= 75:
            return DriftSeverity.NO_DRIFT
        elif score >= 50:
            return DriftSeverity.MINOR_DRIFT
        elif score >= 25:
            return DriftSeverity.SIGNIFICANT_DRIFT
        else:
            return DriftSeverity.CRITICAL_DRIFT

    def _assess_source_agreement(self, claim: Claim) -> DriftSeverity:
        """Assess drift based on source agreement/disagreement."""
        if not claim.evidence:
            return DriftSeverity.UNKNOWN

        # Simple heuristic: if multiple high-credibility sources exist
        # and claim is still contradicted, that's stronger drift signal
        high_cred = [e for e in claim.evidence if (e.credibility_score or 0) >= 0.7]
        if len(high_cred) >= 2 and claim.temporal_status in (
            TemporalStatus.CONTRADICTED, TemporalStatus.CURRENTLY_FALSE
        ):
            return DriftSeverity.CRITICAL_DRIFT

        return DriftSeverity.NO_DRIFT

    def _aggregate_severity(self, votes: List[DriftSeverity]) -> DriftSeverity:
        """Take the worst severity from all signals."""
        if not votes:
            return DriftSeverity.UNKNOWN

        rank = {
            DriftSeverity.NO_DRIFT: 0,
            DriftSeverity.UNKNOWN: 1,
            DriftSeverity.MINOR_DRIFT: 2,
            DriftSeverity.SIGNIFICANT_DRIFT: 3,
            DriftSeverity.CRITICAL_DRIFT: 4,
        }

        # Filter out UNKNOWN unless it's the only signal
        non_unknown = [v for v in votes if v != DriftSeverity.UNKNOWN]
        if not non_unknown:
            return DriftSeverity.UNKNOWN

        return max(non_unknown, key=lambda v: rank.get(v, 0))

    def _severity_rank(self, severity: DriftSeverity) -> int:
        """Get numeric rank for severity."""
        return {
            DriftSeverity.NO_DRIFT: 0,
            DriftSeverity.UNKNOWN: 1,
            DriftSeverity.MINOR_DRIFT: 2,
            DriftSeverity.SIGNIFICANT_DRIFT: 3,
            DriftSeverity.CRITICAL_DRIFT: 4,
        }.get(severity, 0)

    def _compute_drift_score(self, severity: DriftSeverity, signals: Dict) -> float:
        """Compute a 0-1 drift score from severity and signals."""
        base = {
            DriftSeverity.NO_DRIFT: 0.0,
            DriftSeverity.UNKNOWN: 0.2,
            DriftSeverity.MINOR_DRIFT: 0.4,
            DriftSeverity.SIGNIFICANT_DRIFT: 0.7,
            DriftSeverity.CRITICAL_DRIFT: 0.95,
        }.get(severity, 0.2)

        # Adjust slightly based on freshness if available
        freshness_sig = signals.get("freshness_signal", {})
        if freshness_sig:
            score = freshness_sig.get("score", 50)
            # Low freshness increases drift score
            freshness_adj = (100 - score) / 500  # max ±0.2
            base = min(1.0, max(0.0, base + freshness_adj))

        return round(base, 3)

    def _build_description(
        self, claim: Claim, severity: DriftSeverity, signals: Dict
    ) -> str:
        """Build a human-readable drift description."""
        if severity == DriftSeverity.NO_DRIFT:
            return "No temporal knowledge drift detected. The claim appears current."

        parts = []
        if severity == DriftSeverity.CRITICAL_DRIFT:
            parts.append("Critical knowledge drift detected.")
        elif severity == DriftSeverity.SIGNIFICANT_DRIFT:
            parts.append("Significant knowledge drift detected.")
        elif severity == DriftSeverity.MINOR_DRIFT:
            parts.append("Minor knowledge drift detected.")

        # Add context from signals
        status_sig = signals.get("status_signal", {})
        if status_sig.get("temporal_status") in ("OUTDATED", "SUPERSEDED", "CURRENTLY_FALSE"):
            parts.append(f"Temporal status: {status_sig['temporal_status']}.")

        transition_sig = signals.get("transition_signal", {})
        if transition_sig.get("event_types"):
            types = ", ".join(transition_sig["event_types"])
            parts.append(f"Detected events: {types}.")

        return " ".join(parts)
