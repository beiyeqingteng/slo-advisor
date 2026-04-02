from fastapi import APIRouter

from src.api.services import router as services_router
from src.api.dependencies import router as dependencies_router
from src.api.recommendations import router as recommendations_router
from src.api.slos import router as slos_router
from src.api.impact import router as impact_router
from src.api.graph import router as graph_router
from src.api.audit import router as audit_router

api_router = APIRouter()
api_router.include_router(services_router)
api_router.include_router(dependencies_router)
api_router.include_router(recommendations_router)
api_router.include_router(slos_router)
api_router.include_router(impact_router)
api_router.include_router(graph_router)
api_router.include_router(audit_router)
