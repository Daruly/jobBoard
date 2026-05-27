from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr


class JobBase(BaseModel):
    title: str
    description: str
    location: str | None = None
    is_open: bool = True


class JobCreate(JobBase):
    pass


class JobUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    location: str | None = None
    is_open: bool | None = None


class JobOut(JobBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


class ApplicationCreate(BaseModel):
    name: str
    email: EmailStr
    message: str


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    name: str
    email: str
    message: str
    created_at: datetime
