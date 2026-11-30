from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.dependencies import SessionDep

# Excluded from OpenAPI: it is for Docker/the load balancer, not part of the frontend contract
router = APIRouter(include_in_schema=False)


@router.get("/health")
async def health(session: SessionDep) -> dict[str, str]:
    """200 if the app is alive and the database responds; otherwise 503."""
    try:
        await session.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ok"}
