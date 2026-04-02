from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.graph.builder import GraphStore


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Build graph on startup (will be populated after seed)
    app.state.graph_store = GraphStore()
    yield


app = FastAPI(
    title="SLO Advisor",
    description="AI-assisted SLO recommendation system for microservices",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health():
    return {"status": "ok"}
