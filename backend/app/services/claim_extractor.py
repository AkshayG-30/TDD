

import json
import uuid
from typing import List

from app.core.logging import get_logger
from app.models.schemas import Claim

logger = get_logger("claim_extractor")

EXTRACTION_SYSTEM_PROMPT = """You are a factual claim extraction system.

Given text, extract ONLY factual claims that can be verified. Return a JSON array.

Each claim object must have:
- "text": the exact factual claim as a concise statement
- "claim_type": one of: software_version, release_date, feature_description, 
  pricing, regulation, scientific_fact, statistic, product_spec, 
  company_info, geographic, historical, technical_spec, general_fact
- "model_confidence": a float between 0.0 and 1.0 indicating your confidence that this claim is actually stated as a fact in the source text.

IGNORE and DO NOT extract:
- Opinions or subjective statements
- Greetings or conversational filler
- Pure explanations without verifiable facts
- Questions
- Hedged/uncertain statements ("might be", "could be")

Return ONLY a valid JSON array. No markdown, no explanation.

Example output:
[
  {"text": "Python 3.12 was released in October 2023", "claim_type": "release_date", "model_confidence": 0.95},
  {"text": "FastAPI supports async request handling", "claim_type": "feature_description", "model_confidence": 0.98}
]"""


class ClaimExtractor:
    """Extracts structured factual claims from LLM-generated text."""

    def __init__(self, llm_service):
        self.llm_service = llm_service

    async def extract_claims(self, text: str) -> List[Claim]:
        """Extract factual claims from the given text.
        
        Args:
            text: The LLM-generated answer text to extract claims from.
            
        Returns:
            A list of structured Claim objects.
        """
        logger.info(f"Extracting claims from text ({len(text)} chars)")

        try:
            raw_response = await self.llm_service.generate_with_system(
                prompt=f"Extract factual claims from the following text:\n\n{text}",
                system_prompt=EXTRACTION_SYSTEM_PROMPT,
                max_tokens=500,
            )
            claims = self._parse_claims(raw_response)
            logger.info(f"Extracted {len(claims)} claims")
            return claims
        except Exception as e:
            logger.error(f"Claim extraction failed: {e}")
            # Fallback: treat entire text as a single claim
            return [
                Claim(
                    claim_id=f"C{uuid.uuid4().hex[:6].upper()}",
                    text=text[:500],
                    claim_type="general_fact",
                    model_confidence=0.5,
                )
            ]

    def _parse_claims(self, raw_response: str) -> List[Claim]:
        """Parse LLM output into structured claims."""
        # Strip markdown code fences if present
        cleaned = raw_response.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            # Remove first and last lines (code fences)
            lines = [l for l in lines if not l.strip().startswith("```")]
            cleaned = "\n".join(lines)

        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse claims JSON: {e}. Raw: {cleaned[:200]}")
            return [
                Claim(
                    claim_id=f"C{uuid.uuid4().hex[:6].upper()}",
                    text=cleaned[:500],
                    claim_type="general_fact",
                    model_confidence=0.5,
                )
            ]

        if not isinstance(parsed, list):
            parsed = [parsed]

        claims = []
        for i, item in enumerate(parsed):
            if not isinstance(item, dict):
                continue
            text = item.get("text", "").strip()
            if not text:
                continue
                
            confidence = item.get("model_confidence")
            if confidence is None or not isinstance(confidence, (int, float)):
                confidence = 0.85
            
            # Bound confidence between 0.0 and 1.0
            confidence = max(0.0, min(1.0, float(confidence)))
            
            claims.append(
                Claim(
                    claim_id=f"C{str(i + 1).zfill(3)}",
                    text=text,
                    claim_type=item.get("claim_type", "general_fact"),
                    model_confidence=confidence,
                )
            )

        return claims
