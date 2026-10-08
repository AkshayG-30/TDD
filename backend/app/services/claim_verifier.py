"""Claim Verifier — compares claims against retrieved evidence.

Determines verification status: SUPPORTED, CONTRADICTED, UNCERTAIN, POTENTIALLY_OUTDATED, UNVERIFIED.
"""

import json
from typing import List, Optional

from app.core.logging import get_logger
from app.models.schemas import (
    Claim, EvidenceItem, Verification, VerificationStatus,
)

logger = get_logger("claim_verifier")

VERIFICATION_SYSTEM_PROMPT = """You are a factual claim verification system.

Given a CLAIM and EVIDENCE, determine whether the evidence supports or contradicts the claim.

Consider:
1. Does the evidence directly support the claim?
2. Does the evidence contradict the claim with different facts?
3. Is the evidence recent enough to be relevant?
4. Does the evidence come from an authoritative source?
5. Does the evidence mention specific versions, dates, or numbers?

Return ONLY a valid JSON object:
{
    "status": "SUPPORTED|CONTRADICTED|UNCERTAIN|POTENTIALLY_OUTDATED",
    "confidence": 0.0-1.0,
    "reasoning": "Brief explanation of the verification result"
}

Rules:
- SUPPORTED: Evidence clearly confirms the claim
- CONTRADICTED: Evidence clearly shows different/newer information
- POTENTIALLY_OUTDATED: Evidence suggests the claim was once true but may no longer be current
- UNCERTAIN: Not enough evidence to determine

Never fabricate evidence. If you cannot verify, use UNCERTAIN."""


class ClaimVerifier:
    """Verifies factual claims against retrieved evidence."""

    def __init__(self, llm_service):
        self.llm_service = llm_service

    async def verify(
        self, claim: Claim, evidence: List[EvidenceItem], current_date: Optional[str] = None
    ) -> Verification:
        """Verify a single claim against evidence.
        
        Args:
            claim: The claim to verify.
            evidence: List of evidence items to check against.
            current_date: Current date string for temporal context.
            
        Returns:
            Verification result with status, confidence, and reasoning.
        """
        logger.info(f"Verifying claim {claim.claim_id}: {claim.text[:60]}...")

        if not evidence:
            logger.warning(f"No evidence available for claim {claim.claim_id}")
            return Verification(
                status=VerificationStatus.UNVERIFIED,
                confidence=0.0,
                reasoning="No evidence was found to verify this claim.",
                evidence_ids=[],
            )

        try:
            prompt = self._build_verification_prompt(claim, evidence, current_date)
            raw = await self.llm_service.generate_with_system(
                prompt=prompt,
                system_prompt=VERIFICATION_SYSTEM_PROMPT,
                max_tokens=350,
            )
            result = self._parse_verification(raw, evidence)
            if result:
                logger.info(f"Claim {claim.claim_id}: {result.status} (confidence={result.confidence})")
                return result
        except Exception as e:
            logger.error(f"Verification failed for {claim.claim_id}: {e}")

        # Fallback: heuristic verification
        return self._heuristic_verify(claim, evidence)

    def _build_verification_prompt(
        self, claim: Claim, evidence: List[EvidenceItem], current_date: Optional[str]
    ) -> str:
        evidence_text = "\n\n".join(
            f"[{e.evidence_id}] Source: {e.source}\nTitle: {e.title}\nSnippet: {e.snippet}"
            for e in evidence
        )
        date_context = f"\nCurrent date: {current_date}" if current_date else ""
        return (
            f"CLAIM: \"{claim.text}\"\n"
            f"CLAIM TYPE: {claim.claim_type}\n"
            f"{date_context}\n\n"
            f"EVIDENCE:\n{evidence_text}\n\n"
            f"Verify whether the evidence supports or contradicts this claim."
        )

    def _parse_verification(
        self, raw: str, evidence: List[EvidenceItem]
    ) -> Optional[Verification]:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            lines = [l for l in lines if not l.strip().startswith("```")]
            cleaned = "\n".join(lines)

        try:
            parsed = json.loads(cleaned)
            status_str = parsed.get("status", "UNCERTAIN").upper()
            valid_statuses = {s.value for s in VerificationStatus}
            if status_str not in valid_statuses:
                status_str = "UNCERTAIN"

            confidence = float(parsed.get("confidence", 0.5))
            confidence = max(0.0, min(1.0, confidence))

            return Verification(
                status=VerificationStatus(status_str),
                confidence=confidence,
                reasoning=parsed.get("reasoning", "Verification completed."),
                evidence_ids=[e.evidence_id for e in evidence],
            )
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"Failed to parse verification result: {e}")
            return None

    def _heuristic_verify(
        self, claim: Claim, evidence: List[EvidenceItem]
    ) -> Verification:
        """Simple keyword-matching fallback verification."""
        claim_lower = claim.text.lower()
        evidence_text = " ".join(e.snippet.lower() for e in evidence)

        # Check for version-type contradictions
        import re
        claim_versions = set(re.findall(r'\d+\.\d+(?:\.\d+)?', claim.text))
        evidence_versions = set(re.findall(r'\d+\.\d+(?:\.\d+)?', evidence_text))

        if claim_versions and evidence_versions:
            if claim_versions & evidence_versions:
                return Verification(
                    status=VerificationStatus.SUPPORTED,
                    confidence=0.75,
                    reasoning="Version numbers in evidence match the claim.",
                    evidence_ids=[e.evidence_id for e in evidence],
                )
            else:
                return Verification(
                    status=VerificationStatus.POTENTIALLY_OUTDATED,
                    confidence=0.45,
                    reasoning=f"Evidence mentions versions {evidence_versions} while claim mentions {claim_versions}.",
                    evidence_ids=[e.evidence_id for e in evidence],
                )

        # Generic keyword overlap check
        claim_words = set(claim_lower.split())
        evidence_words = set(evidence_text.split())
        overlap = len(claim_words & evidence_words) / max(len(claim_words), 1)

        if overlap > 0.5:
            return Verification(
                status=VerificationStatus.SUPPORTED,
                confidence=0.6,
                reasoning="Moderate keyword overlap between claim and evidence.",
                evidence_ids=[e.evidence_id for e in evidence],
            )
        else:
            return Verification(
                status=VerificationStatus.UNCERTAIN,
                confidence=0.3,
                reasoning="Insufficient overlap between claim and evidence to determine status.",
                evidence_ids=[e.evidence_id for e in evidence],
            )
