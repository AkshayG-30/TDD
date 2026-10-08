"""Temporal Sensitivity Classifier — determines if a claim is likely to change over time.

Categories: STATIC, LOW, MEDIUM, HIGH
"""

import json
from typing import Optional

from app.core.logging import get_logger
from app.models.schemas import TemporalSensitivity, TemporalSensitivityLevel

logger = get_logger("temporal_classifier")

CLASSIFICATION_SYSTEM_PROMPT = """You are a temporal sensitivity classifier.

Given a factual claim, determine how likely the information is to change over time.

Categories:
- STATIC: Universal truths, mathematical facts, physical laws (e.g., "Newton's second law is F=ma")
- LOW: Historical facts, well-established knowledge unlikely to change (e.g., "The capital of France is Paris")
- MEDIUM: Information that changes occasionally (e.g., "Company X has 50,000 employees")
- HIGH: Information that changes frequently (e.g., "The latest Python version is 3.12", "AWS Lambda supports Node.js 20")

Return ONLY a valid JSON object with:
- "level": one of STATIC, LOW, MEDIUM, HIGH
- "reason": a brief explanation (one sentence)

Example: {"level": "HIGH", "reason": "Software version information changes frequently with new releases."}"""


class TemporalSensitivityClassifier:
    """Classifies how likely a factual claim is to become outdated."""

    def __init__(self, llm_service):
        self.llm_service = llm_service

    async def classify(self, claim_text: str) -> TemporalSensitivity:
        """Classify the temporal sensitivity of a claim.
        
        Args:
            claim_text: The factual claim text to classify.
            
        Returns:
            TemporalSensitivity with level and reason.
        """
        logger.info(f"Classifying temporal sensitivity: {claim_text[:80]}...")

        try:
            raw = await self.llm_service.generate_with_system(
                prompt=f"Classify the temporal sensitivity of this claim:\n\n\"{claim_text}\"",
                system_prompt=CLASSIFICATION_SYSTEM_PROMPT,
                max_tokens=100,
            )
            result = self._parse_classification(raw)
            if result:
                logger.info(f"Classification: {result.level} — {result.reason}")
                return result
        except Exception as e:
            logger.error(f"Temporal classification failed: {e}")

        # Fallback: use keyword heuristic
        return self._heuristic_classify(claim_text)

    def _parse_classification(self, raw: str) -> Optional[TemporalSensitivity]:
        """Parse LLM classification response."""
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            lines = [l for l in lines if not l.strip().startswith("```")]
            cleaned = "\n".join(lines)

        try:
            parsed = json.loads(cleaned)
            level = parsed.get("level", "MEDIUM").upper()
            reason = parsed.get("reason", "Classification based on content analysis.")

            if level not in ["STATIC", "LOW", "MEDIUM", "HIGH"]:
                level = "MEDIUM"

            return TemporalSensitivity(
                level=TemporalSensitivityLevel(level),
                reason=reason,
            )
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"Failed to parse classification: {e}")
            return None

    def _heuristic_classify(self, claim_text: str) -> TemporalSensitivity:
        """Keyword-based fallback classification."""
        lower = claim_text.lower()

        high_keywords = [
            "latest", "current", "newest", "recent", "version",
            "now supports", "currently", "as of", "updated",
            "price", "cost", "released", "supports runtime",
        ]
        medium_keywords = [
            "employees", "revenue", "population", "ceo", "president",
            "headquarter", "market share", "regulation",
        ]
        static_keywords = [
            "law of", "theorem", "equation", "constant",
            "speed of light", "newton", "einstein", "formula",
        ]

        if any(kw in lower for kw in static_keywords):
            return TemporalSensitivity(
                level=TemporalSensitivityLevel.STATIC,
                reason="Claim appears to reference a universal/scientific constant.",
            )
        elif any(kw in lower for kw in high_keywords):
            return TemporalSensitivity(
                level=TemporalSensitivityLevel.HIGH,
                reason="Claim contains keywords indicating frequently changing information.",
            )
        elif any(kw in lower for kw in medium_keywords):
            return TemporalSensitivity(
                level=TemporalSensitivityLevel.MEDIUM,
                reason="Claim contains keywords indicating occasionally changing information.",
            )
        else:
            return TemporalSensitivity(
                level=TemporalSensitivityLevel.LOW,
                reason="No strong temporal indicators detected.",
            )
