"""Public API envelopes; domain models remain in kship.models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    status: str = "ok"
    product: str = "KSHIP — Global Shipyard Worker Adaptation AI"
    version: str = "0.1.0"
    mode: str = "offline"


class ValidationResponse(BaseModel):
    model_config = ConfigDict(extra="allow")
    valid: bool
    errors: list[Any] = Field(default_factory=list)
    warnings: list[Any] = Field(default_factory=list)


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: list[dict[str, Any]] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    error: ErrorDetail
