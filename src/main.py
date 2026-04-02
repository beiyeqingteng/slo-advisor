from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, Request

from src.api import api_router
from src.api.deps import verify_api_key
from src.database import async_session
from src.graph.builder import GraphStore
from src.pipeline.orchestrator import run_full_pipeline


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.graph_store = GraphStore()
    async with async_session() as session:
        await app.state.graph_store.rebuild(session)
    yield


app = FastAPI(
    title="SLO Advisor",
    description="AI-assisted SLO recommendation system for microservices",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(api_router)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/api/v1/pipeline/run", tags=["pipeline"])
async def trigger_pipeline(
    request: Request,
    _: str = Depends(verify_api_key),
):
    """Manually trigger the recommendation pipeline. For demo use."""
    async with async_session() as session:
        count = await run_full_pipeline(session, request.app.state.graph_store)
    return {"status": "completed", "services_processed": count}
