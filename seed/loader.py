"""Seed loader: reads JSON files, generates synthetic 30-day metrics, embeds knowledge chunks."""
import asyncio
import json
import logging
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import sqlalchemy

from src.config import settings
from src.database import async_session, engine
from src.models import (
    Base, Service, ServiceTier, ServiceType, Edge, CallType, Criticality, EdgeStatus,
    Metric, MetricName, MetricUnit, KnowledgeChunk, DocumentType,
)

logger = logging.getLogger(__name__)
DATA_DIR = Path(__file__).parent / "data"

METRIC_PROFILES = {
    "CRITICAL": {"avail_mean": 99.95, "avail_std": 0.02, "lat_mean": 120, "lat_std": 20, "err_mean": 0.03, "err_std": 0.01},
    "IMPORTANT": {"avail_mean": 99.8, "avail_std": 0.05, "lat_mean": 300, "lat_std": 60, "err_mean": 0.1, "err_std": 0.03},
    "STANDARD": {"avail_mean": 99.5, "avail_std": 0.1, "lat_mean": 600, "lat_std": 120, "err_mean": 0.3, "err_std": 0.08},
    "EXTERNAL": {"avail_mean": 99.9, "avail_std": 0.03, "lat_mean": 200, "lat_std": 50, "err_mean": 0.05, "err_std": 0.02},
    "DATASTORE": {"avail_mean": 99.99, "avail_std": 0.005, "lat_mean": 5, "lat_std": 2, "err_mean": 0.01, "err_std": 0.005},
}


def _load_json(filename: str) -> list:
    with open(DATA_DIR / filename) as f:
        return json.load(f)


async def _embed_texts(texts: list[str]) -> list[list[float]]:
    """Get embeddings from Azure OpenAI, or generate random vectors if no credentials."""
    if not settings.azure_openai_endpoint or not settings.azure_openai_api_key:
        logger.warning("No Azure OpenAI credentials — using random embeddings for seed data")
        return [np.random.randn(settings.embedding_dimensions).tolist() for _ in texts]

    import openai
    client = openai.AsyncAzureOpenAI(
        azure_endpoint=settings.azure_openai_endpoint,
        api_key=settings.azure_openai_api_key,
        api_version=settings.azure_openai_embedding_api_version,
    )
    response = await client.embeddings.create(model=settings.azure_openai_embedding_deployment, input=texts)
    return [item.embedding for item in response.data]


async def seed_all():
    """Main seed function: load services, deps, metrics, and knowledge chunks."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as session:
        # 1. Services
        services_data = _load_json("services.json")
        name_to_id = {}
        for s in services_data:
            svc = Service(
                service_name=s["service_name"],
                tier=ServiceTier(s["tier"]),
                owner=s["owner"],
                type=ServiceType(s["type"]),
            )
            session.add(svc)
            await session.flush()
            name_to_id[s["service_name"]] = svc.id
        logger.info(f"Seeded {len(services_data)} services")

        # 2. Dependencies
        deps_data = _load_json("dependencies.json")
        for d in deps_data:
            from_id = name_to_id.get(d["from"])
            to_id = name_to_id.get(d["to"])
            if from_id and to_id:
                session.add(Edge(
                    from_id=from_id, to_id=to_id,
                    call_type=CallType(d["call_type"]),
                    criticality=Criticality(d["criticality"]),
                    status=EdgeStatus.CONFIRMED,
                ))
        logger.info(f"Seeded {len(deps_data)} dependencies")

        # 3. Synthetic metrics (30 days, 1 sample per day per metric type)
        now = datetime.now(timezone.utc)
        np.random.seed(42)
        metric_count = 0
        for svc_data in services_data:
            svc_id = name_to_id[svc_data["service_name"]]
            svc_type = svc_data["type"]
            tier = svc_data["tier"]
            profile_key = svc_type if svc_type in ("EXTERNAL", "DATASTORE") else tier
            profile = METRIC_PROFILES.get(profile_key, METRIC_PROFILES["STANDARD"])

            for day_offset in range(30):
                ts = now - timedelta(days=30 - day_offset)
                metrics = [
                    (MetricName.AVAILABILITY, max(98.0, np.random.normal(profile["avail_mean"], profile["avail_std"])), MetricUnit.PERCENT),
                    (MetricName.P95_LATENCY, max(1.0, np.random.normal(profile["lat_mean"], profile["lat_std"])), MetricUnit.MS),
                    (MetricName.ERROR_RATE, max(0.001, np.random.normal(profile["err_mean"], profile["err_std"])), MetricUnit.PERCENT),
                    (MetricName.THROUGHPUT, max(100, np.random.normal(10000, 2000)), MetricUnit.RPS),
                ]
                for mt, val, unit in metrics:
                    session.add(Metric(
                        service_id=svc_id, timestamp=ts,
                        metric_type=mt, value=round(val, 4), unit=unit,
                    ))
                    metric_count += 1
        logger.info(f"Seeded {metric_count} metric rows")

        # 4. Knowledge chunks (runbooks + templates + incidents)
        all_chunks = []

        for doc_file, doc_type in [
            ("runbooks.json", DocumentType.RUNBOOK),
            ("templates.json", DocumentType.SLO_TEMPLATE),
            ("incidents.json", DocumentType.INCIDENT),
        ]:
            try:
                docs = _load_json(doc_file)
            except FileNotFoundError:
                logger.warning(f"Seed file {doc_file} not found, skipping")
                continue

            for doc in docs:
                chunk = KnowledgeChunk(
                    document_type=doc_type,
                    source_name=doc.get("source", doc_file),
                    section_title=doc.get("section"),
                    chunk_text=doc["text"],
                    service_tags=doc.get("service_tags", []),
                    tier=doc.get("tier"),
                )
                all_chunks.append(chunk)
                session.add(chunk)

        await session.flush()

        # Embed runbook + template chunks (not incidents — they use FTS)
        embeddable = [c for c in all_chunks if c.document_type != DocumentType.INCIDENT]
        if embeddable:
            texts = [c.chunk_text for c in embeddable]
            embeddings = await _embed_texts(texts)
            for chunk, emb in zip(embeddable, embeddings):
                chunk.embedding = emb

        # Generate tsvector for all chunks
        for chunk in all_chunks:
            await session.execute(
                sqlalchemy.text(
                    "UPDATE knowledge_chunks SET tsv = to_tsvector('english', :text) WHERE id = :id"
                ),
                {"text": chunk.chunk_text, "id": chunk.id},
            )

        logger.info(f"Seeded {len(all_chunks)} knowledge chunks")
        await session.commit()

    logger.info("Seed complete!")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(seed_all())
