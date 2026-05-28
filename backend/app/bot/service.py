from collections.abc import Sequence
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.cache import (
    cache_delete,
    get_application_stats,
    get_job_views_batch,
)
from app.models import Application, Job

JOBS_PAGE_SIZE = 5
APPS_PAGE_SIZE = 5
OPEN_JOBS_CACHE_KEY = "jobs:open"


async def list_jobs(session: AsyncSession, page: int) -> tuple[Sequence[Job], bool]:
    offset = page * JOBS_PAGE_SIZE
    stmt = (
        select(Job)
        .order_by(desc(Job.created_at))
        .offset(offset)
        .limit(JOBS_PAGE_SIZE + 1)
    )
    rows = list((await session.execute(stmt)).scalars().all())
    has_next = len(rows) > JOBS_PAGE_SIZE
    return rows[:JOBS_PAGE_SIZE], has_next


async def get_job(session: AsyncSession, job_id: int) -> Job | None:
    return await session.get(Job, job_id)


async def count_applications(session: AsyncSession, job_id: int) -> int:
    stmt = select(func.count(Application.id)).where(Application.job_id == job_id)
    return int((await session.execute(stmt)).scalar_one())


async def create_job(
    session: AsyncSession, *, title: str, location: str | None, description: str
) -> Job:
    job = Job(title=title, location=location, description=description, is_open=True)
    session.add(job)
    await session.commit()
    await session.refresh(job)
    await cache_delete(OPEN_JOBS_CACHE_KEY)
    return job


async def update_job_field(
    session: AsyncSession, job_id: int, field: str, value: Any
) -> Job | None:
    job = await session.get(Job, job_id)
    if job is None:
        return None
    setattr(job, field, value)
    await session.commit()
    await session.refresh(job)
    await cache_delete(OPEN_JOBS_CACHE_KEY)
    return job


async def toggle_job_status(session: AsyncSession, job_id: int) -> Job | None:
    job = await session.get(Job, job_id)
    if job is None:
        return None
    job.is_open = not job.is_open
    await session.commit()
    await session.refresh(job)
    await cache_delete(OPEN_JOBS_CACHE_KEY)
    return job


async def delete_job(session: AsyncSession, job_id: int) -> bool:
    job = await session.get(Job, job_id)
    if job is None:
        return False
    await session.delete(job)
    await session.commit()
    await cache_delete(OPEN_JOBS_CACHE_KEY)
    return True


async def list_applications(
    session: AsyncSession, job_id: int, page: int
) -> tuple[Sequence[Application], bool]:
    offset = page * APPS_PAGE_SIZE
    stmt = (
        select(Application)
        .where(Application.job_id == job_id)
        .order_by(desc(Application.created_at))
        .offset(offset)
        .limit(APPS_PAGE_SIZE + 1)
    )
    rows = list((await session.execute(stmt)).scalars().all())
    has_next = len(rows) > APPS_PAGE_SIZE
    return rows[:APPS_PAGE_SIZE], has_next


async def stats() -> dict[str, Any]:
    return await get_application_stats()


async def views_for(job_ids: list[int]) -> dict[int, int]:
    return await get_job_views_batch(job_ids)
