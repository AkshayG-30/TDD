"""Response Generator — produces the final corrected/annotated answer.

Combines original question, initial answer, claims, verification results,
evidence, and freshness scores to generate a comprehensive final response.
"""

from typing import List, Optional

from app.core.logging import get_logger
from app.models.schemas import (
    Claim, TemporalRisk, VerificationStatus, TemporalStatus
)

logger = get_logger("response_generator")

FINAL_ANSWER_SYSTEM_PROMPT = """You are a temporal response synthesis system. Generate a final, accurate answer.

Given:
- Original question
- Reference date (if applicable)
- Initial LLM answer
- Verified claims with evidence and temporal drift analysis

Rules:
1. If a claim has drifted (e.g., DEPRECATED, SUPERSEDED, REMOVED, CURRENTLY_FALSE), correct it using the evidence.
2. PRESERVE HISTORICAL CONTEXT: If a claim was true in the past but is false now, explain both (e.g., "Library X historically used API Y, but as of version Z, it is deprecated. The current approach is...").
3. If UNCERTAIN or CONFLICTING, indicate the uncertainty clearly.
4. If CURRENTLY_TRUE, include confidently.
5. NEVER fabricate information. Only use provided evidence.
6. Keep the answer concise and factual.
7. Do not include meta-commentary about the verification process.

Return ONLY the final answer text. No JSON, no markdown headers."""



class ResponseGenerator:
    """Generates the final response combining all pipeline results."""

    def __init__(self, llm_service):
        self.llm_service = llm_service

    async def generate_final_response(
        self,
        question: str,
        initial_answer: str,
        claims: List[Claim],
        reference_date: Optional[str] = None,
    ) -> str:
        """Generate a corrected/annotated final answer for v0.4."""
        
        # Build claims context
        claims_context = []
        for i, c in enumerate(claims):
            context = f"Claim {i+1}: {c.text}\\nStatus: {c.temporal_status}\\n"
            if hasattr(c, "evidence") and c.evidence:
                context += f"Evidence snippet: {c.evidence[0].snippet}\\n"
            claims_context.append(context)

        prompt = (
            f"Original Question: {question}\\n"
            f"Reference Date: {reference_date or 'None'}\\n"
            f"Frozen Model Answer: {initial_answer}\\n\\n"
            "=== Verified Claims & Current World State ===\\n"
            + "\\n".join(claims_context)
            + "\\n\\nPlease generate the corrected final answer."
        )

        try:
            # Check if llm_service has generate_current_evidence (v0.4)
            if hasattr(self.llm_service, "generate_current_evidence"):
                return await self.llm_service.generate_current_evidence(
                    prompt, FINAL_ANSWER_SYSTEM_PROMPT, max_tokens=350
                )
            else:
                return await self.llm_service.generate_with_system(
                    prompt, FINAL_ANSWER_SYSTEM_PROMPT, max_tokens=350
                )
        except Exception as e:
            logger.error(f"Failed to generate final response: {e}")
            return f"[Error: Failed to generate response - {e}]"
            
    async def generate_final_answer(self, *args, **kwargs):
        # Backward comp
        return await self.generate_final_response(*args, **kwargs)
