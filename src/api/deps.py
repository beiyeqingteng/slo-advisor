from fastapi import Header, HTTPException

from src.config import settings
from src.database import get_db  # noqa: F401 — re-export


async def verify_api_key(x_api_key: str = Header(..., alias="X-API-Key")) -> str:
    if x_api_key != settings.api_key:
        raise HTTPException(
            status_code=401,
            detail={"error": {"code": "UNAUTHORIZED", "message": "Invalid API key"}},
        )
    return x_api_key
