"""Temporal Intent extraction service for v0.4.

Analyzes the user's question to determine its temporal intent and volatility,
independent of any single keyword matching.
"""
import json
from typing import Dict, Any, Optional
from datetime import datetime, timezone

from app.core.logging import get_logger
from app.models.schemas import TemporalIntent
from app.services.llm_service import LLMService

logger = get_logger("temporal_intent")


class TemporalIntentService:
    def __init__(self, llm_service: Optional[LLMService] = None):
        self.llm_service = llm_service or LLMService()

    async def analyze_intent(self, question: str, reference_date: Optional[str] = None) -> Dict[str, Any]:
        """Analyze a question to determine its temporal intent and volatility.
        
        Args:
            question: The user's query.
            reference_date: Optional reference date string (e.g. "2026-09-23").
            
        Returns:
            Dict containing intent, volatility_level, and expected_dates.
        """
        prompt = (
            f"Analyze the following question and determine its temporal intent.\n"
            f"Question: \"{question}\"\n"
            f"Reference Date: {reference_date or 'Not provided (assume current)'}\n\n"
            "Return a JSON object with the following keys:\n"
            "1. 'intent': One of ['CURRENT', 'HISTORICAL', 'FUTURE', 'RANGE', 'STATIC', 'UNKNOWN']\n"
            "2. 'volatility_level': Integer 0-4 (0 = extremely stable, 1 = slow changing, 2 = moderate, 3 = fast changing, 4 = highly volatile)\n"
            "3. 'expected_dates': List of any explicit or implicit dates/years mentioned (or empty list)\n"
            "4. 'reason': Brief explanation of your classification."
        )

        system_prompt = (
            "You are a Temporal Intent Analyzer. Your job is to classify questions based on how their answers change over time.\n"
            "STATIC = Mathematical truths, historical constants (e.g., When was Lincoln born?).\n"
            "CURRENT = Asking about the state of the world right now (e.g., Who is the CEO?).\n"
            "HISTORICAL = Asking about a specific past state (e.g., Who was the CEO in 2018?).\n"
            "FUTURE = Asking about scheduled future events.\n"
            "RANGE = Asking about a period of time.\n"
            "Ensure the output is strictly valid JSON."
        )

        try:
            # We use the current evidence model to do this quick NLP task
            # In a full production setup, this could be a small specialized model.
            response_text = await self.llm_service.generate_current_evidence(
                prompt, system_prompt, max_tokens=150
            )
            
            # Simple JSON extraction
            start = response_text.find('{')
            end = response_text.rfind('}') + 1
            if start != -1 and end != 0:
                json_str = response_text[start:end]
                data = json.loads(json_str)
                return {
                    "intent": TemporalIntent(data.get("intent", "UNKNOWN")),
                    "volatility_level": int(data.get("volatility_level", 2)),
                    "expected_dates": data.get("expected_dates", []),
                    "reason": data.get("reason", "")
                }
        except Exception as e:
            logger.error(f"Failed to analyze temporal intent: {e}")
            
        # Fallback heuristic
        return self._fallback_intent(question)

    def _fallback_intent(self, question: str) -> Dict[str, Any]:
        """Simple fallback heuristics if LLM fails."""
        lower = question.lower()
        if "was" in lower or "did" in lower or "20" in lower or "19" in lower:
            intent = TemporalIntent.HISTORICAL
        elif "current" in lower or "now" in lower or "latest" in lower or "is" in lower:
            intent = TemporalIntent.CURRENT
        else:
            intent = TemporalIntent.UNKNOWN

        volatility = 2
        if "stock" in lower or "price" in lower or "weather" in lower:
            volatility = 4
        elif "capital" in lower or "born" in lower or "math" in lower:
            volatility = 0
            
        return {
            "intent": intent,
            "volatility_level": volatility,
            "expected_dates": [],
            "reason": "Fallback heuristic applied due to LLM error."
        }
