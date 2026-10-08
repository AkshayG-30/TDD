"""Embedding Service — provider-agnostic text embedding generation.

Supports Sentence Transformers (local, no API key needed) and a Mock provider.
Architecture allows swapping to any embedding API later.
"""

import numpy as np
from abc import ABC, abstractmethod
from typing import List, Optional

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("embedding_service")


class EmbeddingProvider(ABC):
    """Abstract interface for embedding providers."""

    @abstractmethod
    async def embed(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for a list of texts."""
        pass

    @abstractmethod
    def get_dimension(self) -> int:
        """Return the embedding dimension."""
        pass

    @abstractmethod
    def get_model_name(self) -> str:
        """Return the model identifier."""
        pass


class MockEmbeddingProvider(EmbeddingProvider):
    """Mock provider that returns random-ish embeddings for testing."""

    DIMENSION = 384

    async def embed(self, texts: List[str]) -> List[List[float]]:
        """Return deterministic fake embeddings based on text hash."""
        embeddings = []
        for text in texts:
            # Use hash for deterministic but varied output
            seed = hash(text) % (2**31)
            rng = np.random.RandomState(seed)
            vec = rng.randn(self.DIMENSION).astype(float)
            # Normalize
            norm = np.linalg.norm(vec)
            if norm > 0:
                vec = vec / norm
            embeddings.append(vec.tolist())
        return embeddings

    def get_dimension(self) -> int:
        return self.DIMENSION

    def get_model_name(self) -> str:
        return "mock-embeddings-v1"


class SentenceTransformerProvider(EmbeddingProvider):
    """Local Sentence Transformers embedding provider.

    Uses all-MiniLM-L6-v2 (384-dim) by default. Runs on CPU.
    No API key needed — model is downloaded and cached locally.
    """

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError:
            raise ImportError(
                "sentence-transformers required. Install with: pip install sentence-transformers"
            )
        logger.info(f"Loading embedding model: {model_name} (first load downloads ~90MB)")
        self._model = SentenceTransformer(model_name)
        self._model_name = model_name
        self._dimension = self._model.get_sentence_embedding_dimension()
        logger.info(f"Embedding model loaded: {model_name} (dim={self._dimension})")

    async def embed(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings locally using Sentence Transformers."""
        if not texts:
            return []
        # SentenceTransformer.encode is synchronous but fast on CPU
        embeddings = self._model.encode(texts, normalize_embeddings=True)
        return embeddings.tolist()

    def get_dimension(self) -> int:
        return self._dimension

    def get_model_name(self) -> str:
        return self._model_name


class EmbeddingService:
    """Main embedding service that delegates to the configured provider."""

    def __init__(self, provider: Optional[EmbeddingProvider] = None):
        if provider:
            self.provider = provider
        else:
            self.provider = self._create_provider()
        logger.info(
            f"EmbeddingService initialized: {self.provider.get_model_name()} "
            f"(dim={self.provider.get_dimension()})"
        )

    def _create_provider(self) -> EmbeddingProvider:
        """Create provider based on configuration."""
        settings = get_settings()
        if settings.embedding_provider == "sentence_transformers":
            try:
                return SentenceTransformerProvider(model_name=settings.embedding_model)
            except Exception as e:
                logger.warning(f"Failed to load sentence-transformers: {e}. Falling back to mock.")
                return MockEmbeddingProvider()
        else:
            return MockEmbeddingProvider()

    async def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for texts."""
        return await self.provider.embed(texts)

    async def embed_single(self, text: str) -> List[float]:
        """Generate embedding for a single text."""
        results = await self.provider.embed([text])
        return results[0] if results else []

    def get_dimension(self) -> int:
        """Get embedding dimension."""
        return self.provider.get_dimension()
