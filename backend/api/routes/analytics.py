from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from backend.api.deps import TokenUser, get_token_user, get_db
from backend.services.analytics_service import AnalyticsService

import logging

logger = logging.getLogger(__name__)

router = APIRouter()
analytics_service = AnalyticsService()


@router.get("/activity")
async def get_activity(
    days: int = Query(7, ge=1, le=30),
    current_user: TokenUser = Depends(get_token_user),
    db: AsyncSession = Depends(get_db),
):
    """Return the query activity timeline for the authenticated user."""
    activity = await analytics_service.get_user_activity(
        user_id=current_user.id,
        db=db,
        days=days,
    )
    logger.debug("[analytics:activity_queried] user_id=%d days=%d", current_user.id, days)
    return {"activity": activity}
