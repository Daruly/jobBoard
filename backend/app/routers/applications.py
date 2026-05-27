from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.deps import require_admin
from app.models import Application
from app.schemas import ApplicationOut

router = APIRouter()


@router.get(
    "/admin/applications",
    response_model=list[ApplicationOut],
    dependencies=[Depends(require_admin)],
)
async def admin_list_applications(
    job_id: int | None = None,
    session: AsyncSession = Depends(get_session),
):
    query = select(Application).order_by(Application.created_at.desc())
    if job_id is not None:
        query = query.where(Application.job_id == job_id)
    result = await session.execute(query)
    return result.scalars().all()
