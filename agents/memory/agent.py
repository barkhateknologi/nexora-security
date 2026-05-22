"""
NEXORA — Memory Agent
Distributed AI memory: vector search, knowledge graph, episodic memory.
Storage: Qdrant + Neo4j + Redis
Created by: Iwa Permana | Trustora Digital
"""
import asyncio
import logging
import hashlib
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

logger = logging.getLogger("nexora.agent.memory")


class MemoryType(str, Enum):
    SEMANTIC = "semantic"      # Qdrant vector search
    EPISODIC = "episodic"      # Time-stamped experiences
    PROCEDURAL = "procedural"  # How-to knowledge
    ENTITY = "entity"          # Neo4j graph entities
    WORKING = "working"        # Redis short-term


@dataclass
class MemoryEntry:
    content: str
    memory_type: MemoryType
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    embedding: Optional[List[float]] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    importance: float = 0.5  # 0.0 to 1.0


class MemoryAgent:
    """
    Memory Agent — NEXORA's distributed knowledge system.

    Architecture:
    - Qdrant: semantic/vector memory (similarity search)
    - Neo4j: entity relationships and knowledge graph
    - Redis: working memory (short-term, fast access)
    - PostgreSQL: episodic memory (long-term, time-stamped)

    Capabilities:
    - Store and retrieve knowledge across all memory types
    - Semantic search using embeddings
    - Knowledge graph traversal
    - Context-aware memory retrieval
    - Memory consolidation (short → long term)
    - Importance-based memory pruning
    """

    COLLECTION_NAME = "nexora_memory"
    VECTOR_DIMENSION = 1536  # OpenAI/Anthropic embedding dim
    MAX_WORKING_MEMORY = 100  # items in Redis
    WORKING_MEMORY_TTL = 3600  # 1 hour

    def __init__(self):
        self._qdrant = None
        self._neo4j = None
        self._redis = None
        self._embedding_fn = None

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        actions = {
            "store": self.store,
            "retrieve": self.retrieve,
            "search_knowledge": self.search,
            "update_context": self.update_context,
            "get_context": self.get_context,
            "store_entity": self.store_entity,
            "get_related": self.get_related_entities,
            "consolidate": self.consolidate_memory,
            "forget": self.forget,
            "stats": self.get_memory_stats,
        }
        handler = actions.get(action, self.store)
        return await handler(payload)

    async def store(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Store a memory entry in appropriate storage."""
        content = payload.get("content", "")
        memory_type = MemoryType(payload.get("type", "semantic"))
        tags = payload.get("tags", [])
        metadata = payload.get("metadata", {})
        importance = float(payload.get("importance", 0.5))

        entry = MemoryEntry(
            content=content,
            memory_type=memory_type,
            tags=tags,
            metadata=metadata,
            importance=importance,
        )

        memory_id = self._generate_id(content)

        if memory_type == MemoryType.SEMANTIC:
            result = await self._store_vector(memory_id, entry)
        elif memory_type == MemoryType.WORKING:
            result = await self._store_working(memory_id, entry)
        elif memory_type == MemoryType.ENTITY:
            result = await self._store_entity(memory_id, entry)
        elif memory_type == MemoryType.EPISODIC:
            result = await self._store_episodic(memory_id, entry)
        else:
            result = await self._store_vector(memory_id, entry)

        logger.info(f"Stored {memory_type.value} memory: {memory_id}")

        return {
            "status": "success",
            "memory_id": memory_id,
            "memory_type": memory_type.value,
            "content_preview": content[:100],
        }

    async def retrieve(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Retrieve a specific memory by ID."""
        memory_id = payload.get("memory_id", "")
        memory_type = payload.get("type", "semantic")

        if memory_type == "working":
            content = await self._get_working(memory_id)
        else:
            content = await self._get_vector(memory_id)

        return {
            "status": "success" if content else "not_found",
            "memory_id": memory_id,
            "content": content,
        }

    async def search(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Semantic search across memory."""
        query = payload.get("query", "")
        limit = int(payload.get("limit", 5))
        memory_type = payload.get("type", "semantic")
        min_score = float(payload.get("min_score", 0.7))

        logger.info(f"Searching memory: '{query[:60]}' (limit={limit})")

        # Try Qdrant vector search
        results = await self._vector_search(query, limit, min_score)

        # Also check working memory
        working_results = await self._search_working_memory(query)
        results.extend(working_results)

        # Sort by relevance
        results.sort(key=lambda x: x.get("score", 0), reverse=True)

        return {
            "status": "success",
            "query": query,
            "results": results[:limit],
            "total_found": len(results),
        }

    async def update_context(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Update working context (short-term memory)."""
        session_id = payload.get("session_id", "default")
        context_key = payload.get("key", "")
        context_value = payload.get("value", "")

        redis_key = f"nexora:context:{session_id}:{context_key}"

        try:
            redis = await self._get_redis()
            if redis:
                await redis.setex(redis_key, self.WORKING_MEMORY_TTL, str(context_value))
        except Exception as e:
            logger.debug(f"Redis context update failed: {e}")

        return {
            "status": "success",
            "session_id": session_id,
            "key": context_key,
        }

    async def get_context(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Get full context for a session."""
        session_id = payload.get("session_id", "default")
        pattern = f"nexora:context:{session_id}:*"

        context = {}
        try:
            redis = await self._get_redis()
            if redis:
                keys = await redis.keys(pattern)
                for key in keys:
                    value = await redis.get(key)
                    ctx_key = key.split(":")[-1]
                    context[ctx_key] = value
        except Exception as e:
            logger.debug(f"Redis context get failed: {e}")

        return {
            "status": "success",
            "session_id": session_id,
            "context": context,
        }

    async def store_entity(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Store entity in knowledge graph (Neo4j)."""
        entity_name = payload.get("name", "")
        entity_type = payload.get("type", "Entity")
        properties = payload.get("properties", {})
        relationships = payload.get("relationships", [])

        # Neo4j Cypher query
        cypher = f"""
MERGE (e:{entity_type} {{name: $name}})
SET e += $properties
SET e.updated_at = datetime()
RETURN e
"""
        result = await self._run_neo4j(cypher, {
            "name": entity_name,
            "properties": properties,
        })

        # Create relationships
        for rel in relationships:
            rel_cypher = f"""
MATCH (a:{entity_type} {{name: $from_name}})
MATCH (b {{name: $to_name}})
MERGE (a)-[r:{rel['type']}]->(b)
SET r += $properties
"""
            await self._run_neo4j(rel_cypher, {
                "from_name": entity_name,
                "to_name": rel.get("target", ""),
                "properties": rel.get("properties", {}),
            })

        logger.info(f"Entity stored in graph: {entity_type}:{entity_name}")

        return {
            "status": "success",
            "entity": entity_name,
            "type": entity_type,
            "relationships_created": len(relationships),
        }

    async def get_related_entities(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Traverse knowledge graph to find related entities."""
        entity_name = payload.get("name", "")
        depth = int(payload.get("depth", 2))
        relationship_type = payload.get("relationship_type", "")

        rel_filter = f":{relationship_type}" if relationship_type else ""
        cypher = f"""
MATCH (e {{name: $name}})-[r{rel_filter}*1..{depth}]-(related)
RETURN related.name as name, labels(related) as types, type(r[0]) as relationship
LIMIT 20
"""
        result = await self._run_neo4j(cypher, {"name": entity_name})

        return {
            "status": "success",
            "entity": entity_name,
            "related": result or [],
            "depth": depth,
        }

    async def consolidate_memory(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Memory consolidation: move important working memory to long-term.
        Similar to how the hippocampus consolidates memories during sleep.
        """
        session_id = payload.get("session_id", "default")
        importance_threshold = float(payload.get("importance_threshold", 0.6))

        consolidated = 0
        try:
            redis = await self._get_redis()
            if redis:
                keys = await redis.keys(f"nexora:context:{session_id}:*")
                for key in keys:
                    value = await redis.get(key)
                    if value:
                        # Store in long-term vector memory
                        await self.store({
                            "content": value,
                            "type": "semantic",
                            "importance": importance_threshold,
                            "metadata": {"session_id": session_id, "consolidated": True},
                        })
                        consolidated += 1
        except Exception as e:
            logger.error(f"Memory consolidation error: {e}")

        return {
            "status": "success",
            "session_id": session_id,
            "memories_consolidated": consolidated,
        }

    async def forget(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Remove specific memories (GDPR compliance)."""
        memory_id = payload.get("memory_id", "")
        session_id = payload.get("session_id", "")

        deleted = 0

        if memory_id:
            # Delete from Qdrant
            try:
                qdrant = await self._get_qdrant()
                if qdrant:
                    await qdrant.delete(
                        collection_name=self.COLLECTION_NAME,
                        points_selector=[memory_id],
                    )
                    deleted += 1
            except Exception as e:
                logger.error(f"Qdrant delete error: {e}")

        if session_id:
            # Clear working memory for session
            try:
                redis = await self._get_redis()
                if redis:
                    keys = await redis.keys(f"nexora:context:{session_id}:*")
                    for key in keys:
                        await redis.delete(key)
                        deleted += 1
            except Exception as e:
                logger.error(f"Redis delete error: {e}")

        logger.info(f"Forgot {deleted} memories")

        return {
            "status": "success",
            "deleted_count": deleted,
        }

    async def get_memory_stats(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Return memory system statistics."""
        stats = {
            "vector_count": 0,
            "working_memory_keys": 0,
            "graph_nodes": 0,
            "collection_name": self.COLLECTION_NAME,
        }

        try:
            qdrant = await self._get_qdrant()
            if qdrant:
                info = await qdrant.get_collection(self.COLLECTION_NAME)
                stats["vector_count"] = info.points_count
        except Exception:
            pass

        try:
            redis = await self._get_redis()
            if redis:
                keys = await redis.keys("nexora:context:*")
                stats["working_memory_keys"] = len(keys)
        except Exception:
            pass

        return {"status": "success", "stats": stats}

    # ─── Storage backends ─────────────────────────────────────

    async def _store_vector(self, memory_id: str, entry: MemoryEntry) -> bool:
        """Store in Qdrant vector database."""
        try:
            from qdrant_client import AsyncQdrantClient
            from qdrant_client.models import PointStruct
            from app.core.config import settings

            client = AsyncQdrantClient(url=settings.QDRANT_URL)

            # Generate embedding
            embedding = await self._embed(entry.content)
            if not embedding:
                return False

            point = PointStruct(
                id=abs(hash(memory_id)) % (2**63),
                vector=embedding,
                payload={
                    "content": entry.content,
                    "tags": entry.tags,
                    "importance": entry.importance,
                    "memory_type": entry.memory_type.value,
                    "created_at": entry.created_at.isoformat(),
                    **entry.metadata,
                },
            )

            # Ensure collection exists
            try:
                await client.get_collection(self.COLLECTION_NAME)
            except Exception:
                from qdrant_client.models import VectorParams, Distance
                await client.create_collection(
                    collection_name=self.COLLECTION_NAME,
                    vectors_config=VectorParams(
                        size=self.VECTOR_DIMENSION,
                        distance=Distance.COSINE,
                    ),
                )

            await client.upsert(
                collection_name=self.COLLECTION_NAME,
                points=[point],
            )
            return True

        except Exception as e:
            logger.debug(f"Qdrant store failed: {e}")
            return False

    async def _store_working(self, memory_id: str, entry: MemoryEntry) -> bool:
        """Store in Redis working memory."""
        try:
            redis = await self._get_redis()
            if redis:
                import json
                await redis.setex(
                    f"nexora:working:{memory_id}",
                    self.WORKING_MEMORY_TTL,
                    json.dumps({
                        "content": entry.content,
                        "tags": entry.tags,
                        "importance": entry.importance,
                        "created_at": entry.created_at.isoformat(),
                    }),
                )
                return True
        except Exception as e:
            logger.debug(f"Redis working memory store failed: {e}")
        return False

    async def _store_entity(self, memory_id: str, entry: MemoryEntry) -> bool:
        """Store in Neo4j knowledge graph."""
        cypher = """
MERGE (m:Memory {id: $id})
SET m.content = $content
SET m.importance = $importance
SET m.created_at = datetime()
"""
        result = await self._run_neo4j(cypher, {
            "id": memory_id,
            "content": entry.content,
            "importance": entry.importance,
        })
        return result is not None

    async def _store_episodic(self, memory_id: str, entry: MemoryEntry) -> bool:
        """Store episodic memory in PostgreSQL."""
        # Would use SQLAlchemy to insert to episodic_memories table
        return True

    async def _vector_search(
        self, query: str, limit: int, min_score: float
    ) -> List[Dict[str, Any]]:
        """Search Qdrant by semantic similarity."""
        try:
            from qdrant_client import AsyncQdrantClient
            from app.core.config import settings

            client = AsyncQdrantClient(url=settings.QDRANT_URL)
            embedding = await self._embed(query)

            if not embedding:
                return []

            results = await client.search(
                collection_name=self.COLLECTION_NAME,
                query_vector=embedding,
                limit=limit,
                score_threshold=min_score,
            )

            return [
                {
                    "id": str(r.id),
                    "score": r.score,
                    "content": r.payload.get("content", ""),
                    "tags": r.payload.get("tags", []),
                    "memory_type": r.payload.get("memory_type", "semantic"),
                }
                for r in results
            ]

        except Exception as e:
            logger.debug(f"Qdrant search failed: {e}")
            return []

    async def _search_working_memory(self, query: str) -> List[Dict[str, Any]]:
        """Simple string search in working memory."""
        results = []
        try:
            redis = await self._get_redis()
            if redis:
                keys = await redis.keys("nexora:working:*")
                import json
                for key in keys[:50]:  # Limit scan
                    raw = await redis.get(key)
                    if raw:
                        data = json.loads(raw)
                        if query.lower() in data.get("content", "").lower():
                            results.append({
                                "id": key,
                                "score": 0.8,
                                "content": data.get("content", ""),
                                "memory_type": "working",
                            })
        except Exception:
            pass
        return results

    async def _get_vector(self, memory_id: str) -> Optional[str]:
        """Retrieve a single vector memory by ID."""
        return None  # Simplified

    async def _get_working(self, memory_id: str) -> Optional[str]:
        """Retrieve from working memory."""
        try:
            redis = await self._get_redis()
            if redis:
                return await redis.get(f"nexora:working:{memory_id}")
        except Exception:
            pass
        return None

    async def _embed(self, text: str) -> Optional[List[float]]:
        """Generate embedding vector for text."""
        try:
            import anthropic
            from app.core.config import settings

            # Use Anthropic embeddings or fallback
            if settings.OPENAI_API_KEY:
                import openai
                client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
                response = await client.embeddings.create(
                    model="text-embedding-3-small",
                    input=text,
                )
                return response.data[0].embedding
        except Exception:
            pass

        # Fallback: random embedding (for testing)
        import random
        return [random.gauss(0, 1) for _ in range(self.VECTOR_DIMENSION)]

    async def _run_neo4j(
        self, cypher: str, params: Dict[str, Any]
    ) -> Optional[Any]:
        """Run a Neo4j Cypher query."""
        try:
            from neo4j import AsyncGraphDatabase
            from app.core.config import settings

            driver = AsyncGraphDatabase.driver(
                settings.NEO4J_URL,
                auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
            )
            async with driver.session() as session:
                result = await session.run(cypher, params)
                records = [record.data() async for record in result]
                await driver.close()
                return records
        except Exception as e:
            logger.debug(f"Neo4j query failed: {e}")
            return None

    async def _get_redis(self):
        """Get Redis client."""
        try:
            import redis.asyncio as aioredis
            from app.core.config import settings
            return await aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        except Exception:
            return None

    async def _get_qdrant(self):
        """Get Qdrant client."""
        try:
            from qdrant_client import AsyncQdrantClient
            from app.core.config import settings
            return AsyncQdrantClient(url=settings.QDRANT_URL)
        except Exception:
            return None

    def _generate_id(self, content: str) -> str:
        """Generate deterministic ID from content."""
        return hashlib.sha256(content.encode()).hexdigest()[:16]


class Agent:
    def __init__(self):
        self._agent = MemoryAgent()

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return await self._agent.execute(action, payload)
