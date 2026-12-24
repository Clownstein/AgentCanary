from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(max_length=255)
    password: str = Field(min_length=1, max_length=256)


class AdminUserOut(BaseModel):
    id: UUID
    email: str
    role: str

    model_config = ConfigDict(from_attributes=True)


class LoginResponse(BaseModel):
    user: AdminUserOut
    csrf_token: str


class ExperimentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=120)
    description: str = ""
    configuration: dict[str, Any] = Field(default_factory=dict)
    start_at: datetime | None = None
    end_at: datetime | None = None
    status: str = Field(default="draft", pattern="^(draft|running|paused|completed)$")


class ExperimentPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = None
    configuration: dict[str, Any] | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    status: str | None = Field(default=None, pattern="^(draft|running|paused|completed)$")


class ExperimentOut(BaseModel):
    id: UUID
    name: str
    description: str
    configuration: dict[str, Any]
    start_at: datetime | None
    end_at: datetime | None
    status: str

    model_config = ConfigDict(from_attributes=True)


class SettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    settings: dict[str, Any]


class AlertPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: str = Field(pattern="^(open|investigating|resolved)$")


class MessageResponse(BaseModel):
    status: str
    message: str


class AdminUserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=12, max_length=256)
    role: str = Field(pattern="^(viewer|analyst|researcher|admin)$")
