import json
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.cache import cache_delete, cache_get, cache_set, rate_limit_apply
from app.db import get_session
from app.deps import require_admin
from app.email import send_application_confirmation
from app.models import Application, Job
from app.schemas import ApplicationCreate, ApplicationOut, JobCreate, JobOut, JobUpdate

router = APIRouter()

_JOBS_CACHE_KEY = "jobs:open"


@router.get("/jobs", response_model=list[JobOut])
async def list_open_jobs(session: Annotated[AsyncSession, Depends(get_session)]):
    cached = await cache_get(_JOBS_CACHE_KEY)
    if cached is not None:
        return cached

    result = await session.execute(
        select(Job).where(Job.is_open == True).order_by(Job.created_at.desc())  # noqa: E712
    )
    jobs = result.scalars().all()
    data = [JobOut.model_validate(j).model_dump(mode="json") for j in jobs]
    await cache_set(_JOBS_CACHE_KEY, data, ttl=60)
    return jobs


@router.get("/jobs/{job_id}", response_model=JobOut)
async def get_job(job_id: int, session: Annotated[AsyncSession, Depends(get_session)]):
    job = await session.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


@router.post("/jobs/{job_id}/apply", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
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

    allowed = await rate_limit_apply(body.email)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="You may only submit one application per hour",
        )

    application = Application(
        job_id=job_id,
        name=body.name,
        email=body.email,
        message=body.message,
    )
    session.add(application)
    await session.commit()
    await session.refresh(application)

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
