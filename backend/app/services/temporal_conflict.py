"""Temporal Conflict Detection — determines how old and new evidence relate.

Core logic for the research contribution:
  Was a claim superseded? Contradicted? Still valid? Conflicting? Unknown?

Records the evidence supporting each temporal decision.
"""

import re
from typing import List, Optional, Tuple

from app.core.logging import get_logger
from app.models.schemas import (
    Claim, EvidenceItem, TemporalStatus, VerificationStatus,
)

logger = get_logger("temporal_conflict")


class TemporalConflictDetector:
    """Detects temporal conflicts between claim and evidence.

    Determines whether:
    - A claim was superseded by newer information
    - A claim was contradicted by current evidence
    - A claim remains valid
    - Evidence is conflicting
    - Current state cannot be determined
    """

    def detect(
        self,
        claim: Claim,
        evidence: List[EvidenceItem],
        verification_status: Optional[VerificationStatus] = None,
    ) -> Tuple[TemporalStatus, str, List[str]]:
        """Detect temporal status of a claim given evidence.

        Args:
            claim: The claim to evaluate.
            evidence: Retrieved evidence items.
            verification_status: LLM-based verification result.

        Returns:
            Tuple of (TemporalStatus, reasoning: str, supporting_evidence_ids: List[str])
        """
        if not evidence:
            return TemporalStatus.UNKNOWN, "No evidence available to determine temporal status.", []

        # Extract version numbers from claim and evidence
        claim_versions = self._extract_versions(claim.text)
        evidence_data = []
        for e in evidence:
            e_versions = self._extract_versions(e.snippet)
            evidence_data.append({
                "evidence_id": e.evidence_id,
                "versions": e_versions,
                "snippet": e.snippet,
                "publication_date": e.publication_date,
                "source_type": e.source_type,
            })

        all_evidence_versions = set()
        for ed in evidence_data:
            all_evidence_versions.update(ed["versions"])

        supporting_ids = [e.evidence_id for e in evidence]

        # Case 1: Version-based conflict detection
        if claim_versions and all_evidence_versions:
            return self._version_conflict(
                claim_versions, all_evidence_versions, evidence_data, verification_status
            )

        # Case 2: Use LLM verification status as primary signal
        if verification_status:
            return self._status_based_conflict(
                verification_status, evidence_data, supporting_ids
            )

        # Case 3: Date-based analysis
        dated_evidence = [e for e in evidence if e.publication_date]
        if dated_evidence:
            return self._date_based_conflict(claim, dated_evidence, supporting_ids)

        return TemporalStatus.UNKNOWN, "Insufficient evidence for temporal analysis.", supporting_ids

    def _version_conflict(
        self,
        claim_versions: set,
        evidence_versions: set,
        evidence_data: list,
        verification_status: Optional[VerificationStatus],
    ) -> Tuple[TemporalStatus, str, List[str]]:
        """Analyze version number conflicts."""
        supporting_ids = [ed["evidence_id"] for ed in evidence_data]

        # Exact match — claim is current
        if claim_versions & evidence_versions:
            matching = claim_versions & evidence_versions
            return (
                TemporalStatus.CURRENTLY_TRUE,
                f"Claim version(s) {matching} confirmed by current evidence.",
                supporting_ids,
            )

        # Try to determine if evidence shows newer versions
        claim_max = self._max_version(claim_versions)
        evidence_max = self._max_version(evidence_versions)

        if claim_max and evidence_max:
            if self._version_gt(evidence_max, claim_max):
                # Evidence has a newer version → claim is outdated
                return (
                    TemporalStatus.SUPERSEDED,
                    f"Claim mentions version {claim_max} but evidence shows {evidence_max} is current. "
                    f"The claimed version has been superseded.",
                    supporting_ids,
                )
            elif self._version_gt(claim_max, evidence_max):
                # Claim has a newer version than evidence (unusual)
                return (
                    TemporalStatus.CONFLICTING,
                    f"Claim mentions version {claim_max} but evidence only shows {evidence_max}. "
                    f"Evidence may be outdated.",
                    supporting_ids,
                )

        # Versions differ but can't compare numerically
        return (
            TemporalStatus.CONFLICTING,
            f"Claim versions {claim_versions} differ from evidence versions {evidence_versions}.",
            supporting_ids,
        )

    def _status_based_conflict(
        self,
        verification_status: VerificationStatus,
        evidence_data: list,
        supporting_ids: List[str],
    ) -> Tuple[TemporalStatus, str, List[str]]:
        """Map verification status to temporal status."""
        mapping = {
            VerificationStatus.SUPPORTED: (
                TemporalStatus.CURRENTLY_TRUE,
                "Current evidence supports the claim."
            ),
            VerificationStatus.CONTRADICTED: (
                TemporalStatus.CONTRADICTED,
                "Current evidence directly contradicts the claim."
            ),
            VerificationStatus.POTENTIALLY_OUTDATED: (
                TemporalStatus.OUTDATED,
                "Evidence suggests this information may no longer be current."
            ),
            VerificationStatus.UNCERTAIN: (
                TemporalStatus.UNKNOWN,
                "Verification was inconclusive; temporal status cannot be determined."
            ),
            VerificationStatus.UNVERIFIED: (
                TemporalStatus.UNKNOWN,
                "Claim has not been verified against evidence."
            ),
        }

        status, reason = mapping.get(
            verification_status,
            (TemporalStatus.UNKNOWN, "Unable to determine temporal status.")
        )
        return status, reason, supporting_ids

    def _date_based_conflict(
        self,
        claim: Claim,
        dated_evidence: List[EvidenceItem],
        supporting_ids: List[str],
    ) -> Tuple[TemporalStatus, str, List[str]]:
        """Analyze temporal status based on evidence dates."""
        # Sort by publication date (newest first)
        sorted_evidence = sorted(
            dated_evidence,
            key=lambda e: e.publication_date or e.retrieved_at,
            reverse=True,
        )

        newest = sorted_evidence[0]
        return (
            TemporalStatus.UNKNOWN,
            f"Most recent evidence from {newest.publication_date}. "
            f"Cannot determine temporal status from dates alone.",
            supporting_ids,
        )

    def _extract_versions(self, text: str) -> set:
        """Extract version numbers from text."""
        return set(re.findall(r'\d+\.\d+(?:\.\d+)?', text))

    def _max_version(self, versions: set) -> Optional[str]:
        """Get the highest version number."""
        if not versions:
            return None
        return max(versions, key=self._version_key)

    def _version_key(self, version: str) -> tuple:
        """Convert version string to comparable tuple."""
        return tuple(int(x) for x in version.split("."))

    def _version_gt(self, a: str, b: str) -> bool:
        """Check if version a > version b."""
        return self._version_key(a) > self._version_key(b)
