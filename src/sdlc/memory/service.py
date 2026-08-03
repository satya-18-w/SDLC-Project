"""Fact write/retrieve service backing the `CONTEXT_FACTS` prompt block
(docs/MEMORY.md §4-5).

Retrieval is a plain in-Python cosine-similarity scan over each project's
(or, cross-project, each owner's) recent facts rather than an indexed
pgvector query - see the `MemoryFact` docstring for why, and for what a
higher-volume deployment should do instead.
"""
from __future__ import annotations

import json

from loguru import logger

from src.sdlc.INFRA.models import MemoryFact
from src.sdlc.memory.embeddings import Embedder, cosine_similarity

# Bounds the candidate pool pulled per retrieval before ranking, so a
# long-running project doesn't turn every node prompt into a full table scan.
CANDIDATE_POOL_SIZE = 200

# A design/technical document can run to many thousands of characters; cap
# what's stored per fact so one node's output can't dominate every future
# retrieval's candidate pool.
MAX_FACT_CHARS = 4000


class MemoryService:
    def __init__(self, session_factory, embedder: Embedder) -> None:
        self._session_factory = session_factory
        self._embedder = embedder

    def write_fact(
        self,
        *,
        owner_sub: str,
        project_name: str,
        fact_type: str,
        node: str,
        content: str,
        thread_id: str | None = None,
    ) -> None:
        content = (content or "").strip()[:MAX_FACT_CHARS]
        if not content:
            return
        try:
            embedding = self._embedder.embed(content)
        except Exception as e:  # noqa: BLE001 - a fact write is best-effort
            logger.warning(f"Failed to embed memory fact from node {node!r}: {e}")
            return

        # Called from inside a graph node (not through FastAPI's
        # `Depends(get_db)`), same as `mcp/connection.py::resolve_github_token`
        # - any DB-layer problem here is swallowed so a memory outage never
        # breaks the core SDLC pipeline; facts are a best-effort enrichment.
        try:
            db = self._session_factory()
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Failed to open a DB session to write memory fact: {e}")
            return
        try:
            db.add(
                MemoryFact(
                    owner_sub=owner_sub,
                    project_name=project_name,
                    thread_id=thread_id,
                    fact_type=fact_type,
                    node=node,
                    content=content,
                    embedding=json.dumps(embedding),
                )
            )
            db.commit()
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Failed to write memory fact from node {node!r}: {e}")
        finally:
            db.close()

    def retrieve_context(
        self,
        *,
        owner_sub: str,
        project_name: str,
        query: str,
        fact_types: list[str] | None = None,
        limit: int = 6,
        cross_project: bool = False,
    ) -> str:
        """Returns a `CONTEXT_FACTS`-style block, or `""` if nothing relevant
        exists yet (the common case for a project's first run)."""
        query = (query or "").strip()
        if not query:
            return ""
        try:
            query_vec = self._embedder.embed(query)
        except Exception as e:  # noqa: BLE001 - retrieval is best-effort, never blocks the node
            logger.warning(f"Failed to embed memory query: {e}")
            return ""

        try:
            db = self._session_factory()
        except Exception as e:  # noqa: BLE001 - see write_fact for rationale
            logger.warning(f"Failed to open a DB session to retrieve memory context: {e}")
            return ""
        try:
            q = db.query(MemoryFact).filter(MemoryFact.owner_sub == owner_sub)
            if not cross_project:
                q = q.filter(MemoryFact.project_name == project_name)
            if fact_types:
                q = q.filter(MemoryFact.fact_type.in_(fact_types))
            candidates = q.order_by(MemoryFact.created_at.desc()).limit(CANDIDATE_POOL_SIZE).all()
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Failed to query memory facts: {e}")
            return ""
        finally:
            db.close()

        if not candidates:
            return ""

        scored = []
        for fact in candidates:
            try:
                fact_vec = json.loads(fact.embedding)
            except (ValueError, TypeError):
                continue
            scored.append((cosine_similarity(query_vec, fact_vec), fact))
        scored.sort(key=lambda pair: pair[0], reverse=True)

        top = [fact for _, fact in scored[:limit]]
        if not top:
            return ""

        lines = [f"- [{fact.fact_type}] {fact.content} (from {fact.node})" for fact in top]
        return "Relevant prior context for this project:\n" + "\n".join(lines)
