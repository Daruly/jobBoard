from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.cache import (
    apply_cooldown_remaining,
    cache_delete,
    cache_get,
    cache_set,
    get_job_views_batch,
    incr_application_stats,
    incr_job_views,
    set_apply_cooldown,
)
from app.db import get_session
from app.deps import require_admin
from app.email import send_application_confirmation
from app.models import Application, Job
from app.schemas import (
    ApplicationCreate,
    ApplicationOut,
    JobCreate,
    JobOut,
    JobUpdate,
    JobWithViewsOut,
)

router = APIRouter()

_JOBS_CACHE_KEY = "jobs:open"


@router.get("/jobs", response_model=list[JobWithViewsOut])
async def list_open_jobs(session: Annotated[AsyncSession, Depends(get_session)]):
    cached = await cache_get(_JOBS_CACHE_KEY)
    if cached is not None:
        jobs_data = cached
    else:
        result = await session.execute(
            select(Job).where(Job.is_open == True).order_by(Job.created_at.desc())  # noqa: E712
        )
        jobs = result.scalars().all()
        jobs_data = [JobOut.model_validate(j).model_dump(mode="json") for j in jobs]
        await cache_set(_JOBS_CACHE_KEY, jobs_data, ttl=60)

    ids = [int(j["id"]) for j in jobs_data]
    views_by_id = await get_job_views_batch(ids)
    for j in jobs_data:
        j["views"] = views_by_id.get(int(j["id"]), 0)
    return jobs_data


@router.get("/jobs/{job_id}", response_model=JobWithViewsOut)
async def get_job(job_id: int, session: Annotated[AsyncSession, Depends(get_session)]):
    job = await session.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    views = await incr_job_views(job_id)
    return {**JobOut.model_validate(job).model_dump(mode="json"), "views": views}


@router.post(
    "/jobs/{job_id}/apply",
    response_model=ApplicationOut,
    status_code=status.HTTP_201_CREATED,
)
async def apply_to_job(
    job_id: int,
    body: ApplicationCreate,
    background_tasks: BackgroundTasks,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    job = await session.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if not job.is_open:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Job is closed")

    remaining = await apply_cooldown_remaining(body.email)
    if remaining > 0:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "message": "You may only submit one application per hour",
                "retry_after_seconds": remaining,
            },
            headers={"Retry-After": str(remaining)},
        )
    await set_apply_cooldown(body.email)

    application = Application(
        job_id=job_id,
        name=body.name,
        email=body.email,
        message=body.message,
    )
    session.add(application)
    await session.commit()
    await session.refresh(application)

    await incr_application_stats()

    background_tasks.add_task(
        send_application_confirmation,
        applicant_name=body.name,
        applicant_email=body.email,
        job_title=job.title,
    )

    return application


# ── Admin routes ──────────────────────────────────────────────────────────────


@router.post(
    "/admin/jobs",
    response_model=JobOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
async def admin_create_job(
    body: JobCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    job = Job(**body.model_dump())
    session.add(job)
    await session.commit()
    await session.refresh(job)
    await cache_delete(_JOBS_CACHE_KEY)
    return job


@router.patch(
    "/admin/jobs/{job_id}",
    response_model=JobOut,
    dependencies=[Depends(require_admin)],
)
async def admin_update_job(
    job_id: int,
    body: JobUpdate,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    job = await session.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(job, field, value)

    await session.commit()
    await session.refresh(job)
    await cache_delete(_JOBS_CACHE_KEY)
    return job


@router.get(
    "/admin/jobs",
    response_model=list[JobOut],
    dependencies=[Depends(require_admin)],
)
async def admin_list_jobs(session: Annotated[AsyncSession, Depends(get_session)]):
    result = await session.execute(select(Job).order_by(Job.created_at.desc()))
    return result.scalars().all()
