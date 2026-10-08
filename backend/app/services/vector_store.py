"""Vector Store — provider-agnostic semantic evidence storage and retrieval.

Uses Qdrant for storing evidence document chunks with full metadata.
The interface is provider-independent to allow future swaps.
"""

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.embedding_service import EmbeddingService

logger = get_logger("vector_store")


class VectorStore(ABC):
    """Abstract interface for vector stores."""

    @abstractmethod
    async def initialize(self) -> None:
        """Initialize the store (create collection, etc.)."""
        pass

    @abstractmethod
    async def store_evidence(
        self,
        document_id: str,
        text: str,
        embedding: List[float],
        metadata: Dict[str, Any],
    ) -> str:
        """Store an evidence chunk with metadata. Returns chunk_id."""
        pass

    @abstractmethod
    async def search(
        self,
        query_embedding: List[float],
        limit: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Search for similar evidence. Returns list of results with scores."""
        pass

    @abstractmethod
    async def is_available(self) -> bool:
        """Check if the store is reachable."""
        pass


class QdrantVectorStore(VectorStore):
    """Qdrant-based vector store for evidence storage and retrieval."""

    def __init__(
        self,
        url: str = "http://localhost:6333",
        collection_name: str = "temporal_knowledge",
        api_key: Optional[str] = None,
        dimension: int = 384,
    ):
        self.url = url
        self.collection_name = collection_name
        self.api_key = api_key
        self.dimension = dimension
        self._client = None

    def _get_client(self):
        """Lazy-init the Qdrant client."""
        if self._client is None:
            try:
                from qdrant_client import QdrantClient
                self._client = QdrantClient(
                    url=self.url,
                    api_key=self.api_key if self.api_key else None,
                    timeout=10,
                )
            except ImportError:
                raise ImportError("qdrant-client required. Install with: pip install qdrant-client")
        return self._client

    async def initialize(self) -> None:
        """Create collection if it doesn't exist."""
        try:
            from qdrant_client.models import Distance, VectorParams

            client = self._get_client()
            collections = client.get_collections().collections
            existing = [c.name for c in collections]

            if self.collection_name not in existing:
                client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=self.dimension,
                        distance=Distance.COSINE,
                    ),
                )
                logger.info(f"Created Qdrant collection: {self.collection_name} (dim={self.dimension})")
            else:
                logger.info(f"Qdrant collection exists: {self.collection_name}")
        except Exception as e:
            logger.error(f"Qdrant initialization failed: {e}")
            raise

    async def store_evidence(
        self,
        document_id: str,
        text: str,
        embedding: List[float],
        metadata: Dict[str, Any],
    ) -> str:
        """Store an evidence chunk."""
        from qdrant_client.models import PointStruct
        import hashlib

        chunk_id = str(uuid.uuid4())
        content_hash = hashlib.sha256(text.encode()).hexdigest()

        # Serialize datetime fields to ISO strings
        payload = {
            "document_id": document_id,
            "chunk_id": chunk_id,
            "text": text,
            "content_hash": content_hash,
            **{
                k: (v.isoformat() if isinstance(v, datetime) else v)
                for k, v in metadata.items()
            },
        }

        point = PointStruct(
            id=chunk_id,
            vector=embedding,
            payload=payload,
        )

        client = self._get_client()
        client.upsert(
            collection_name=self.collection_name,
            points=[point],
        )
        logger.debug(f"Stored evidence chunk {chunk_id} for doc {document_id}")
        return chunk_id

    async def search(
        self,
        query_embedding: List[float],
        limit: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Search for semantically similar evidence."""
        from qdrant_client.models import Filter, FieldCondition, MatchValue

        search_filter = None
        if filters:
            conditions = []
            for key, value in filters.items():
                if value is not None:
                    conditions.append(
                        FieldCondition(key=key, match=MatchValue(value=value))
                    )
            if conditions:
                search_filter = Filter(must=conditions)

        client = self._get_client()
        results = client.search(
            collection_name=self.collection_name,
            query_vector=query_embedding,
            limit=limit,
            query_filter=search_filter,
        )

        return [
            {
                "id": str(r.id),
                "score": r.score,
                **r.payload,
            }
            for r in results
        ]

    async def is_available(self) -> bool:
        """Check if Qdrant is reachable."""
        try:
            client = self._get_client()
            client.get_collections()
            return True
        except Exception as e:
            logger.warning(f"Qdrant not available: {e}")
            return False


class VectorStoreService:
    """High-level service combining embedding + vector store operations."""

    def __init__(
        self,
        embedding_service: Optional[EmbeddingService] = None,
        vector_store: Optional[VectorStore] = None,
    ):
        self.embedding_service = embedding_service
        self.vector_store = vector_store
        self._initialized = False

    async def initialize(self) -> bool:
        """Initialize embedding service and vector store. Returns success."""
        try:
            if self.embedding_service is None:
                self.embedding_service = EmbeddingService()
            if self.vector_store is None:
                settings = get_settings()
                self.vector_store = QdrantVectorStore(
                    url=settings.qdrant_url,
                    collection_name=settings.qdrant_collection,
                    api_key=settings.qdrant_api_key,
                    dimension=self.embedding_service.get_dimension(),
                )
            await self.vector_store.initialize()
            self._initialized = True
            logger.info("VectorStoreService initialized successfully")
            return True
        except Exception as e:
            logger.warning(f"VectorStoreService initialization failed: {e}")
            self._initialized = False
            return False

    async def store_and_embed(
        self,
        document_id: str,
        text: str,
        metadata: Dict[str, Any],
    ) -> Optional[str]:
        """Embed text and store in vector store. Returns chunk_id or None."""
        if not self._initialized:
            return None
        try:
            embedding = await self.embedding_service.embed_single(text)
            chunk_id = await self.vector_store.store_evidence(
                document_id=document_id,
                text=text,
                embedding=embedding,
                metadata=metadata,
            )
            return chunk_id
        except Exception as e:
            logger.error(f"store_and_embed failed: {e}")
            return None

    async def semantic_search(
        self,
        query: str,
        limit: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Search for evidence semantically similar to query."""
        if not self._initialized:
            return []
        try:
            query_embedding = await self.embedding_service.embed_single(query)
            return await self.vector_store.search(
                query_embedding=query_embedding,
                limit=limit,
                filters=filters,
            )
        except Exception as e:
            logger.error(f"Semantic search failed: {e}")
            return []

    @property
    def is_available(self) -> bool:
        return self._initialized
