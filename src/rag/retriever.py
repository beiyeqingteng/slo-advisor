from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings


async def retrieve_by_embedding(
    session: AsyncSession,
    query_embedding: list[float],
    threshold: float | None = None,
) -> list[dict]:
    """Retrieve runbook and template chunks via pgvector cosine similarity."""
    if threshold is None:
        threshold = settings.similarity_threshold

    embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"
    result = await session.execute(
        text("""
            SELECT id, document_type, source_name, section_title, chunk_text,
                   1 - (embedding <=> cast(:embedding AS vector)) AS similarity
            FROM knowledge_chunks
            WHERE document_type IN ('RUNBOOK', 'SLO_TEMPLATE')
              AND 1 - (embedding <=> cast(:embedding AS vector)) > :threshold
            ORDER BY embedding <=> cast(:embedding AS vector)
        """),
        {"embedding": embedding_str, "threshold": threshold},
    )
    rows = result.mappings().all()
    return [
        {
            "type": row["document_type"].upper(),
            "source": row["source_name"],
            "section": row["section_title"],
            "text": row["chunk_text"],
            "similarity": float(row["similarity"]),
        }
        for row in rows
    ]


async def retrieve_by_fts(
    session: AsyncSession,
    service_names: list[str],
    tier: str | None = None,
) -> list[dict]:
    """Retrieve incident chunks via full-text search."""
    terms = " | ".join(name.replace("-", " & ") for name in service_names)
    if not terms:
        return []

    query = text("""
        SELECT id, source_name, chunk_text,
               ts_rank(tsv, to_tsquery(:query)) AS rank
        FROM knowledge_chunks
        WHERE document_type = 'INCIDENT'
          AND tsv @@ to_tsquery(:query)
        ORDER BY ts_rank(tsv, to_tsquery(:query)) DESC
    """)
    result = await session.execute(query, {"query": terms})
    rows = result.mappings().all()
    return [
        {
            "type": "INCIDENT",
            "source": row["source_name"],
            "text": row["chunk_text"],
            "rank": float(row["rank"]),
        }
        for row in rows
    ]


async def retrieve_context(
    session: AsyncSession,
    query_embedding: list[float],
    service_names: list[str],
    tier: str | None = None,
) -> list[dict]:
    """Hybrid retrieval: merge embedding + FTS results within token budget."""
    embedding_results = await retrieve_by_embedding(session, query_embedding)
    fts_results = await retrieve_by_fts(session, service_names, tier)

    all_results = []
    for r in embedding_results:
        all_results.append({**r, "score": r["similarity"]})
    for r in fts_results:
        all_results.append({**r, "score": r["rank"]})

    all_results.sort(key=lambda x: x["score"], reverse=True)

    budget = settings.rag_token_budget
    selected = []
    used_tokens = 0
    for r in all_results:
        chunk_tokens = len(r["text"]) // 4
        if used_tokens + chunk_tokens > budget:
            continue
        used_tokens += chunk_tokens
        selected.append(r)

    return selected
