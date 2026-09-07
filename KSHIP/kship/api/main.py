"""FastAPI entry point. All analysis endpoints use the same evidence-first graph."""

from __future__ import annotations

import logging
import os
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from kship.api.schemas import ErrorResponse, HealthResponse, ValidationResponse
from kship.models import EngineeringProfile, IntegratedWorkPackage, ObjectType, ObjectWorkScope, ShipObject
from kship.models.runtime import ReviewItem, RunRequest, RunResult
from kship.retrieval.service import RetrievalRequest, RetrievalResult


logger = logging.getLogger(__name__)


def create_app(service: Any = None) -> FastAPI:
    app = FastAPI(
        title="KSHIP — Global Shipyard Worker Adaptation AI",
        description=("Integrated Work Package의 동일 Object에서 승인된 Baseline과 Target Engineering Profile을 비교합니다. "
                     "모든 결과는 근거 기반 사전 검토 초안이며 현장 승인 작업지시서가 아닙니다. "
                     "POST /compare, /guidance, /runs는 동일한 검증·검색·병렬 분석·검토 경로를 실행합니다."),
        version="0.1.0",
        responses={422: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    )
    app.state.kship_service = service

    def get_service() -> Any:
        if app.state.kship_service is None:
            from kship.core.service import KshipService

            app.state.kship_service = KshipService()
        return app.state.kship_service

    @app.exception_handler(RequestValidationError)
    async def request_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        details = [{"location": list(error["loc"]), "message": error["msg"], "type": error["type"]} for error in exc.errors()]
        return JSONResponse(status_code=422, content={"error": {"code": "INVALID_INPUT", "message": "입력 JSON과 필수 필드를 확인하세요.", "details": details}})

    @app.exception_handler(HTTPException)
    async def http_error(_request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"error": {"code": "HTTP_ERROR", "message": str(exc.detail), "details": []}})

    @app.exception_handler(KeyError)
    async def not_found(_request: Request, exc: KeyError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"error": {"code": "NOT_FOUND", "message": f"요청한 항목을 찾을 수 없습니다: {exc}", "details": []}})

    @app.exception_handler(ValueError)
    async def invalid_selection(_request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"error": {"code": "INVALID_SELECTION", "message": str(exc), "details": []}})

    @app.exception_handler(Exception)
    async def unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("KSHIP request failed", exc_info=exc)
        return JSONResponse(status_code=500, content={"error": {"code": "ANALYSIS_FAILED", "message": "분석을 완료하지 못했습니다. 서버 로그와 데이터 상태를 확인하세요.", "details": []}})

    @app.get("/health", response_model=HealthResponse, tags=["System"])
    def health() -> HealthResponse:
        return HealthResponse(mode=os.getenv("KSHIP_LLM_PROVIDER", "offline"))

    @app.get("/work-packages", response_model=list[IntegratedWorkPackage], tags=["Inputs"])
    def work_packages() -> Any:
        return get_service().list_work_packages()

    @app.post("/work-packages/validate", response_model=ValidationResponse, tags=["Inputs"])
    def validate_work_package(package: IntegratedWorkPackage) -> Any:
        """Validate schema, references, source revision and project applicability."""
        return get_service().validate_work_package(package)

    @app.get("/work-packages/{work_package_id}", response_model=IntegratedWorkPackage, tags=["Inputs"])
    def work_package(work_package_id: str) -> Any:
        result = get_service().get_work_package(work_package_id)
        if result is None:
            raise KeyError(work_package_id)
        return result

    @app.get("/objects", response_model=list[ShipObject], tags=["Inputs"])
    def objects(work_package_id: str | None = None, object_type: ObjectType | None = None) -> list[ShipObject]:
        """Select a work package to disambiguate object IDs reused by scenarios."""
        packages = [get_service().get_work_package(work_package_id)] if work_package_id else get_service().list_work_packages()
        if any(package is None for package in packages):
            raise KeyError(work_package_id)
        results = [obj for package in packages for obj in package.ship_objects]
        return [obj for obj in results if object_type is None or obj.object_type == object_type]

    @app.get("/objects/{object_id}", response_model=ShipObject, tags=["Inputs"])
    def ship_object(object_id: str, work_package_id: str | None = Query(None, description="동일 ID가 여러 작업 묶음에 있을 때 명시")) -> Any:
        result = get_service().get_object(object_id, work_package_id=work_package_id)
        if result is None:
            raise KeyError(object_id)
        return result

    @app.get("/work-scopes/{work_scope_id}", response_model=ObjectWorkScope, tags=["Inputs"])
    def work_scope(work_scope_id: str) -> Any:
        result = get_service().get_work_scope(work_scope_id)
        if result is None:
            raise KeyError(work_scope_id)
        return result

    @app.get("/profiles", response_model=list[EngineeringProfile], tags=["Inputs"])
    def profiles() -> Any:
        return get_service().list_profiles()

    @app.post("/retrieve", response_model=RetrievalResult, tags=["Evidence"])
    def retrieve(request: RetrievalRequest) -> Any:
        """Perform real LlamaIndex retrieval with metadata and effective-date filters."""
        return get_service().retrieve(request)

    @app.post("/compare", response_model=RunResult, tags=["Analysis"])
    async def compare(request: RunRequest) -> Any:
        """Run the complete guarded comparison, including citations and review routing."""
        return await get_service().run(request)

    @app.post("/guidance", response_model=RunResult, tags=["Analysis"])
    async def guidance(request: RunRequest) -> Any:
        """Generate a grounded draft through the same graph; no unverified freeform input."""
        return await get_service().run(request)

    @app.post("/runs", response_model=RunResult, tags=["Analysis"])
    async def run(request: RunRequest) -> Any:
        """Execute LangGraph fan-out/fan-in and persist a complete reviewable result."""
        return await get_service().run(request)

    @app.get("/runs/{run_id}", response_model=RunResult, tags=["Analysis"])
    def run_result(run_id: str) -> Any:
        result = get_service().get_run(run_id)
        if result is None:
            raise KeyError(run_id)
        return result

    @app.get("/reviews", response_model=list[ReviewItem], tags=["Review"])
    def reviews(run_id: str | None = None) -> Any:
        """Inspect engineer/QA review candidates; this API does not issue approval."""
        result = jsonable_encoder(get_service().list_reviews())
        return [item for item in result if run_id is None or item.get("run_id") == run_id]

    return app


app = create_app()
