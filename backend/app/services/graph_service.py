"""Graph Service — Graphiti + Neo4j temporal knowledge graph integration.

Provides temporal knowledge storage, entity/claim tracking, and
historical fact evolution using Graphiti on top of Neo4j.

The graph tracks temporal validity:
  valid_from, valid_until, observed_at, published_at, updated_at
"""

from datetime import datetime, timezone
from typing import Dict, List, Optional, Any

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("graph_service")


class GraphService:
    """Temporal knowledge graph service using Graphiti + Neo4j.

    Initialized as a singleton. Handles:
    - Ingesting verified claims and evidence as episodes
    - Tracking temporal validity of facts
    - Querying historical and current state of knowledge
    """

    def __init__(self):
        self._graphiti = None
        self._neo4j_driver = None
        self._initialized = False

    async def initialize(self) -> bool:
        """Initialize Graphiti + Neo4j connection. Returns success."""
        settings = get_settings()

        if not settings.neo4j_password:
            logger.warning("Neo4j password not configured — graph service disabled")
            return False

        try:
            # Try to initialize Neo4j driver directly first
            from neo4j import AsyncGraphDatabase

            self._neo4j_driver = AsyncGraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_username, settings.neo4j_password),
            )
            # Verify connection
            async with self._neo4j_driver.session(database=settings.neo4j_database) as session:
                result = await session.run("RETURN 1 AS n")
                await result.single()

            logger.info(f"Neo4j connected: {settings.neo4j_uri}")

            # Initialize Graphiti if available
            try:
                from graphiti_core import Graphiti
                from graphiti_core.llm_client import LLMConfig

                self._graphiti = Graphiti(
                    neo4j_uri=settings.neo4j_uri,
                    neo4j_user=settings.neo4j_username,
                    neo4j_password=settings.neo4j_password,
                )
                await self._graphiti.build_indices_and_constraints()
                logger.info("Graphiti initialized with indices and constraints")
            except ImportError:
                logger.warning("graphiti-core not installed — using direct Neo4j only")
            except Exception as e:
                logger.warning(f"Graphiti init failed (using direct Neo4j): {e}")

            self._initialized = True
            return True

        except ImportError:
            logger.warning("neo4j package not installed — graph service disabled")
            return False
        except Exception as e:
            logger.error(f"Graph service initialization failed: {e}")
            return False

    async def ingest_claim(
        self,
        claim_id: str,
        claim_text: str,
        subject: Optional[str] = None,
        predicate: Optional[str] = None,
        object_value: Optional[str] = None,
        temporal_status: str = "UNKNOWN",
        verification_status: str = "UNVERIFIED",
        confidence: float = 0.0,
        evidence_urls: Optional[List[str]] = None,
        domain: str = "general",
        observed_at: Optional[datetime] = None,
    ) -> bool:
        """Ingest a verified claim into the temporal knowledge graph.

        Creates nodes for Entity, Claim, and relationships.
        Tracks temporal validity (valid_from, observed_at).
        """
        if not self._initialized:
            return False

        observed = observed_at or datetime.now(timezone.utc)
        settings = get_settings()

        try:
            # Try Graphiti episode ingestion first
            if self._graphiti:
                episode_body = (
                    f"Claim: {claim_text}\n"
                    f"Subject: {subject or 'unknown'}\n"
                    f"Status: {temporal_status}\n"
                    f"Verification: {verification_status}\n"
                    f"Domain: {domain}\n"
                    f"Observed at: {observed.isoformat()}"
                )
                try:
                    await self._graphiti.add_episode(
                        name=f"claim_{claim_id}",
                        episode_body=episode_body,
                        reference_time=observed,
                        source_description=f"TDD Pipeline verification ({domain})",
                    )
                    logger.info(f"Ingested claim {claim_id} via Graphiti")
                    return True
                except Exception as e:
                    logger.warning(f"Graphiti episode ingestion failed: {e}, falling back to direct Neo4j")

            # Fallback: direct Neo4j ingestion
            if self._neo4j_driver:
                async with self._neo4j_driver.session(database=settings.neo4j_database) as session:
                    await session.run(
                        """
                        MERGE (c:Claim {claim_id: $claim_id})
                        SET c.text = $text,
                            c.subject = $subject,
                            c.predicate = $predicate,
                            c.object_value = $object_value,
                            c.temporal_status = $temporal_status,
                            c.verification_status = $verification_status,
                            c.confidence = $confidence,
                            c.domain = $domain,
                            c.observed_at = datetime($observed_at),
                            c.valid_from = datetime($observed_at),
                            c.updated_at = datetime($updated_at)
                        WITH c
                        MERGE (e:Entity {name: $subject_name})
                        SET e.domain = $domain
                        MERGE (e)-[:HAS_CLAIM]->(c)
                        """,
                        claim_id=claim_id,
                        text=claim_text,
                        subject=subject or "",
                        predicate=predicate or "",
                        object_value=object_value or "",
                        temporal_status=temporal_status,
                        verification_status=verification_status,
                        confidence=confidence,
                        domain=domain,
                        observed_at=observed.isoformat(),
                        updated_at=datetime.now(timezone.utc).isoformat(),
                        subject_name=subject or claim_text[:50],
                    )

                    # Store evidence relationships
                    if evidence_urls:
                        for url in evidence_urls:
                            await session.run(
                                """
                                MATCH (c:Claim {claim_id: $claim_id})
                                MERGE (s:Source {url: $url})
                                MERGE (c)-[:SUPPORTED_BY]->(s)
                                """,
                                claim_id=claim_id,
                                url=url,
                            )

                logger.info(f"Ingested claim {claim_id} directly into Neo4j")
                return True

        except Exception as e:
            logger.error(f"Claim ingestion failed for {claim_id}: {e}")

        return False

    async def query_claim_history(
        self, subject: str, predicate: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Query the temporal history of a claim/entity.

        Returns list of historical states ordered by observation time.
        """
        if not self._initialized or not self._neo4j_driver:
            return []

        settings = get_settings()

        try:
            async with self._neo4j_driver.session(database=settings.neo4j_database) as session:
                query = """
                    MATCH (e:Entity)-[:HAS_CLAIM]->(c:Claim)
                    WHERE toLower(e.name) CONTAINS toLower($subject)
                """
                if predicate:
                    query += " AND toLower(c.predicate) CONTAINS toLower($predicate)"
                query += """
                    RETURN c.claim_id AS claim_id,
                           c.text AS text,
                           c.temporal_status AS temporal_status,
                           c.confidence AS confidence,
                           c.observed_at AS observed_at,
                           c.valid_from AS valid_from,
                           c.domain AS domain
                    ORDER BY c.observed_at DESC
                    LIMIT 20
                """
                result = await session.run(query, subject=subject, predicate=predicate or "")
                records = await result.data()
                return records

        except Exception as e:
            logger.error(f"Claim history query failed: {e}")
            return []

    async def find_superseding_claims(self, claim_text: str) -> List[Dict[str, Any]]:
        """Find claims that might supersede the given claim."""
        if not self._initialized or not self._neo4j_driver:
            return []

        settings = get_settings()

        try:
            async with self._neo4j_driver.session(database=settings.neo4j_database) as session:
                result = await session.run(
                    """
                    MATCH (c:Claim)
                    WHERE c.temporal_status IN ['CURRENTLY_TRUE', 'OUTDATED', 'SUPERSEDED']
                    AND c.text <> $text
                    RETURN c.claim_id AS claim_id,
                           c.text AS text,
                           c.temporal_status AS status,
                           c.observed_at AS observed_at
                    ORDER BY c.observed_at DESC
                    LIMIT 10
                    """,
                    text=claim_text,
                )
                return await result.data()
        except Exception as e:
            logger.error(f"Superseding claims query failed: {e}")
            return []

    @property
    def is_available(self) -> bool:
        return self._initialized

    async def close(self) -> None:
        """Close connections."""
        if self._graphiti:
            try:
                await self._graphiti.close()
            except Exception:
                pass
        if self._neo4j_driver:
            try:
                await self._neo4j_driver.close()
            except Exception:
                pass
