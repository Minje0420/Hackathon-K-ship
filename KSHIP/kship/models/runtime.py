"""Validated transport and persisted execution contracts for the guarded graph."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import Field, model_validator

from kship.models import DifferenceResult, EngineeringProfile, IntegratedWorkPackage, ObjectWorkScope, RequirementCard, ShipObject, StrictModel


class RunRequest(StrictModel):
    work_package_id: str | None = Field(default=None, min_length=1)
    work_package: IntegratedWorkPackage | None = None
    object_id: str | None = Field(default=None, min_length=1)
    work_scope_id: str | None = Field(default=None, min_length=1)
    baseline_profile_id: str | None = Field(default=None, min_length=1)
    target_profile_id: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def exactly_one_work_package_source(self) -> "RunRequest":
        if (self.work_package_id is None) == (self.work_package is None):
            raise ValueError("work_package_id 또는 업로드한 work_package 중 하나를 지정하세요.")
        return self


class ReviewItem(StrictModel):
    review_id: str
    run_id: str
    object_id: str
    difference_id: str | None = None
    reason: str
    status: str = "OPEN"


class AnalyzerState(StrictModel):
    analyzer_id: str
    status: str
    elapsed_ms: float = Field(default=0.0, ge=0)
    started_at: float = 0.0
    ended_at: float = 0.0
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class WorkerBrief(StrictModel):
    title: str = "Worker Difference Brief"
    disclaimer: str = "근거 기반 사전 작업 Difference Brief 초안 · 현장 승인 문서가 아닙니다."
    summary: str = ""
    hold_points: list[str] = Field(default_factory=list)
    safety_ppe: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    llm_provider: str = "offline"


class RunResult(StrictModel):
    run_id: str
    work_package_id: str
    work_package_revision: str
    object_id: str
    work_scope_id: str
    baseline_profile_id: str
    target_profile_id: str
    work_package: IntegratedWorkPackage
    current_object: ShipObject
    work_scope: ObjectWorkScope
    baseline_profile: EngineeringProfile
    target_profile: EngineeringProfile
    differences: list[DifferenceResult] = Field(default_factory=list)
    requirements: list[RequirementCard] = Field(default_factory=list)
    retrieved_nodes: list[dict[str, Any]] = Field(default_factory=list)
    analyzer_states: list[AnalyzerState] = Field(default_factory=list)
    worker_brief: WorkerBrief = Field(default_factory=WorkerBrief)
    counts: dict[str, int] = Field(default_factory=dict)
    reviews: list[ReviewItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    status: str = "COMPLETED"
