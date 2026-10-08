"""LLM Service with pluggable provider abstraction.

Supports Groq, OpenAI, and a Mock provider for local testing.
"""

import json
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Optional

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.schemas import LLMResponse

logger = get_logger("llm_service")


# ──────────────────────────────────────────────
# Provider Interface
# ──────────────────────────────────────────────

class LLMProvider(ABC):
    """Abstract interface for LLM providers."""

    @abstractmethod
    async def generate(
        self, prompt: str, system_prompt: Optional[str] = None, max_tokens: int = 1500
    ) -> str:
        """Generate text from a prompt. Returns raw text."""
        pass

    @abstractmethod
    def get_model_name(self) -> str:
        """Return the model identifier."""
        pass


# ──────────────────────────────────────────────
# Mock Provider
# ──────────────────────────────────────────────

class MockLLMProvider(LLMProvider):
    """Mock provider for local testing without API keys."""

    MOCK_RESPONSES = {
        "default": "Based on my knowledge, I can provide the following information.",
        "version": (
            "The latest version of {topic} is 0.115.0, released in September 2024. "
            "It includes several improvements to performance and new features for "
            "dependency injection and middleware handling."
        ),
        "claim_extraction": json.dumps([
            {
                "text": "The latest version is 0.115.0",
                "claim_type": "software_version"
            },
            {
                "text": "It was released in September 2024",
                "claim_type": "release_date"
            },
            {
                "text": "It includes improvements to dependency injection",
                "claim_type": "feature_description"
            }
        ]),
        "temporal_classification": json.dumps({
            "level": "HIGH",
            "reason": "This claim concerns current software version information which changes frequently with new releases."
        }),
        "verification": json.dumps({
            "status": "POTENTIALLY_OUTDATED",
            "confidence": 0.45,
            "reasoning": "The claimed version may not reflect the most recent release. Evidence suggests newer versions may be available."
        }),
        "final_response": (
            "Based on verification against current sources, the information about {topic} "
            "may not be fully up to date. Please check the official documentation for the "
            "most current version information."
        ),
    }

    def _detect_topic(self, prompt: str) -> str:
        """Extract a rough topic from the prompt for mock responses."""
        lower = prompt.lower()
        for keyword in ["fastapi", "python", "react", "node", "django", "flask", "tensorflow"]:
            if keyword in lower:
                return keyword.capitalize()
        return "the software"

    async def generate(
        self, prompt: str, system_prompt: Optional[str] = None, max_tokens: int = 1500
    ) -> str:
        """Return a mock response based on prompt content."""
        lower = prompt.lower()
        topic = self._detect_topic(prompt)

        # Detect what kind of prompt this is based on system prompt or content
        if system_prompt and "extract" in system_prompt.lower() and "claim" in system_prompt.lower():
            return self.MOCK_RESPONSES["claim_extraction"]
        elif system_prompt and "temporal" in system_prompt.lower():
            return self.MOCK_RESPONSES["temporal_classification"]
        elif system_prompt and "verif" in system_prompt.lower():
            return self.MOCK_RESPONSES["verification"]
        elif system_prompt and "final" in system_prompt.lower():
            return self.MOCK_RESPONSES["final_response"].format(topic=topic)
        elif "version" in lower or "latest" in lower or "current" in lower:
            return self.MOCK_RESPONSES["version"].format(topic=topic)
        else:
            return self.MOCK_RESPONSES["default"]

    def get_model_name(self) -> str:
        return "mock-llm-v1"


# ──────────────────────────────────────────────
# Groq Provider
# ──────────────────────────────────────────────

class GroqLLMProvider(LLMProvider):
    """Groq API provider for fast LLM inference."""

    def __init__(self, api_key: str, model_name: str = "llama-3.3-70b-versatile"):
        try:
            from groq import AsyncGroq
        except ImportError:
            raise ImportError("groq package required. Install with: pip install groq")
        self.client = AsyncGroq(api_key=api_key, timeout=25.0)
        self.model_name = model_name
        logger.info(f"GroqLLMProvider initialized with model: {model_name}")

    def _strip_think_blocks(self, text: str) -> str:
        """Strip <think>...</think> blocks from Qwen-style model outputs."""
        import re
        # Remove think blocks (can be multiline)
        cleaned = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL).strip()
        return cleaned if cleaned else text

    async def generate(
        self, prompt: str, system_prompt: Optional[str] = None, max_tokens: int = 1500
    ) -> str:
        """Generate text using Groq API."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            response = await self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                temperature=0.3,
                max_tokens=max_tokens,
            )
            raw = response.choices[0].message.content or ""
            return self._strip_think_blocks(raw)
        except Exception as e:
            logger.error(f"Groq API error: {e}")
            raise RuntimeError(f"Groq LLM generation failed: {e}")

    def get_model_name(self) -> str:
        return f"groq/{self.model_name}"


# ──────────────────────────────────────────────
# OpenAI Provider
# ──────────────────────────────────────────────

class OpenAIProvider(LLMProvider):
    """OpenAI API provider."""

    def __init__(self, api_key: str, model_name: str = "gpt-4o-mini"):
        try:
            from openai import AsyncOpenAI
        except ImportError:
            raise ImportError("openai package required. Install with: pip install openai")
        self.client = AsyncOpenAI(api_key=api_key)
        self.model_name = model_name

    async def generate(
        self, prompt: str, system_prompt: Optional[str] = None, max_tokens: int = 2000
    ) -> str:
        """Generate text using OpenAI API."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            response = await self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                temperature=0.3,
                max_tokens=max_tokens,
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            raise RuntimeError(f"LLM generation failed: {e}")

    def get_model_name(self) -> str:
        return self.model_name


# ──────────────────────────────────────────────
# LLM Service
# ──────────────────────────────────────────────


class DualModelService:
    """v0.4 Dual-Model Service for managing the Frozen and Current models."""

    def __init__(self):
        self.frozen_model = self._create_provider("frozen")
        self.current_model = self._create_provider("current")
        logger.info(f"DualModelService initialized. Frozen: {self.frozen_model.get_model_name()}, Current: {self.current_model.get_model_name()}")

    def _create_provider(self, model_type: str) -> LLMProvider:
        settings = get_settings()
        
        if model_type == "frozen":
            provider_type = settings.frozen_model_provider
            model_name = settings.frozen_model_name
        else:
            provider_type = settings.current_model_provider
            model_name = settings.current_model_name
            
        if provider_type == "groq":
            if not settings.groq_api_key:
                logger.warning(f"Groq API key not set for {model_type}, falling back to mock provider")
                return MockLLMProvider()
            return GroqLLMProvider(api_key=settings.groq_api_key, model_name=model_name)
        elif provider_type == "openai":
            if not settings.openai_api_key:
                logger.warning(f"OpenAI API key not set for {model_type}, falling back to mock provider")
                return MockLLMProvider()
            return OpenAIProvider(api_key=settings.openai_api_key, model_name=model_name)
        else:
            return MockLLMProvider()

    async def generate_frozen_answer(self, question: str) -> LLMResponse:
        """Generate answer using the frozen model."""
        try:
            answer = await self.frozen_model.generate(
                prompt=question,
                system_prompt="You are a knowledgeable assistant. Answer the following question accurately based on your parametric knowledge."
            )
        except Exception as e:
            logger.error(f"Frozen model generation failed: {e}")
            answer = f"[Error: Frozen LLM unavailable - {e}]"

        return LLMResponse(
            answer=answer,
            model_name=self.frozen_model.get_model_name(),
            timestamp=datetime.now(timezone.utc),
        )

    async def generate_current_evidence(
        self, prompt: str, system_prompt: str, max_tokens: int = 1500
    ) -> str:
        """Generate with the current evidence model."""
        try:
            return await self.current_model.generate(
                prompt=prompt, system_prompt=system_prompt, max_tokens=max_tokens
            )
        except Exception as e:
            logger.error(f"Current evidence model generation failed: {e}")
            return ""

    async def generate_with_system(
        self, prompt: str, system_prompt: str, max_tokens: int = 1500
    ) -> str:
        """Backward compatibility for older services."""
        return await self.generate_current_evidence(prompt, system_prompt, max_tokens=max_tokens)


# Backward compatibility
class LLMService(DualModelService):
    async def generate_answer(self, question: str) -> LLMResponse:
        return await self.generate_frozen_answer(question)
        
    async def generate_with_system(self, prompt: str, system_prompt: str) -> str:
        return await self.generate_current_evidence(prompt, system_prompt)

