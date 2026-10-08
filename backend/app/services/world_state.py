"""World State Reconstruction Engine for v0.4.

Synthesizes multiple EvidenceItems into a best-supported Current World State.
Detects contradictions and computes confidence.
"""
import json
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone

from app.core.logging import get_logger
from app.models.schemas import EvidenceItem, Claim, WorldState, EvidenceStatus
from app.services.llm_service import LLMService

logger = get_logger("world_state")


class WorldStateEngine:
    def __init__(self, llm_service: Optional[LLMService] = None):
        self.llm_service = llm_service or LLMService()

    async def reconstruct_state(self, claim: Claim, evidence: List[EvidenceItem]) -> Dict[str, Any]:
        """Synthesize evidence into a WorldState.
        
        Args:
            claim: The claim to verify against the state.
            evidence: List of clustered, highly-rated evidence items.
            
        Returns:
            Dict containing the world_state, evidence_status, and reasoning.
        """
        if not evidence:
            return {
                "world_state": None,
                "evidence_status": EvidenceStatus.INSUFFICIENT_EVIDENCE,
                "reasoning": "No evidence found."
            }

        snippets = []
        for i, item in enumerate(evidence):
            snippets.append(f"[Source {i+1}] ({item.source}): {item.snippet}")
            
        context_str = "\n".join(snippets)

        prompt = (
            f"You are a World State Reconstruction Engine.\n\n"
            f"Original Claim (from frozen model): \"{claim.text}\"\n\n"
            f"Evidence from Current Search:\n{context_str}\n\n"
            f"Based on the evidence, reconstruct the current factual state of the world regarding this claim.\n"
            "Respond in valid JSON with these keys:\n"
            "1. 'entity': The main subject.\n"
            "2. 'relation': The relationship/predicate.\n"
            "3. 'value': The current factual value (if any).\n"
            "4. 'evidence_status': One of ['SUPPORTED', 'LIKELY_SUPPORTED', 'UNCERTAIN', 'CONFLICTING_EVIDENCE', 'INSUFFICIENT_EVIDENCE'].\n"
            "5. 'reasoning': Brief explanation.\n"
            "6. 'confidence': Float between 0.0 and 1.0."
        )

        system_prompt = "You synthesize multiple pieces of web evidence into a single canonical world state. Be highly strict about facts."

        try:
            response_text = await self.llm_service.generate_current_evidence(
                prompt, system_prompt, max_tokens=200
            )
            start = response_text.find('{')
            end = response_text.rfind('}') + 1
            if start != -1 and end != 0:
                data = json.loads(response_text[start:end])
                
                # Build WorldState object
                world_state = WorldState(
                    entity=data.get("entity", claim.subject or "Unknown"),
                    relation=data.get("relation", claim.predicate or "Unknown"),
                    value=data.get("value", "Unknown"),
                    confidence=float(data.get("confidence", 0.5)),
                    supporting_sources=[e.url for e in evidence]
                )
                
                return {
                    "world_state": world_state,
                    "evidence_status": EvidenceStatus(data.get("evidence_status", EvidenceStatus.UNCERTAIN)),
                    "reasoning": data.get("reasoning", "Parsed from LLM.")
                }
        except Exception as e:
            logger.error(f"Failed to reconstruct world state: {e}")
            
        # Fallback
        return {
            "world_state": WorldState(
                entity=claim.subject or "Unknown",
                relation=claim.predicate or "Unknown",
                value="Unknown",
                confidence=0.5
            ),
            "evidence_status": EvidenceStatus.UNCERTAIN,
            "reasoning": "Fallback due to LLM error."
        }
