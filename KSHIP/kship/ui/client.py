"""Identical demonstration flow through an HTTP API or an in-process service."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from kship.ui.components import plain


class DemoClientError(RuntimeError):
    """An actionable API/service error that can be shown by the demonstration UI."""


class DemoClient:
    def __init__(self, api_url: str = "", service: Any = None):
        self.api_url = api_url.rstrip("/")
        self.service = service
        if not self.api_url and service is None:
            from kship.core.service import KshipService

            self.service = KshipService()

    @property
    def mode_label(self) -> str:
        return f"API 연결 · {self.api_url}" if self.api_url else "Local service · 단일 프로세스"

    def _request(self, method: str, path: str, payload: Any = None) -> Any:
        try:
            with httpx.Client(timeout=180.0) as client:
                response = client.request(method, f"{self.api_url}{path}", json=plain(payload) if payload is not None else None)
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as exc:
            try:
                detail = exc.response.json()
            except ValueError:
                detail = {"message": "API 응답을 읽을 수 없습니다."}
            if isinstance(detail, dict):
                detail = detail.get("error", detail.get("detail", detail))
            if isinstance(detail, dict):
                detail = detail.get("message", detail)
            raise DemoClientError(f"API {exc.response.status_code}: {detail}") from exc
        except httpx.RequestError as exc:
            raise DemoClientError("API에 연결하지 못했습니다. FastAPI 실행 여부와 KSHIP_API_URL을 확인하세요.") from exc

    def list_work_packages(self) -> list[dict[str, Any]]:
        return self._request("GET", "/work-packages") if self.api_url else plain(self.service.list_work_packages())

    def list_profiles(self) -> list[dict[str, Any]]:
        return self._request("GET", "/profiles") if self.api_url else plain(self.service.list_profiles())

    def validate_work_package(self, package: dict[str, Any]) -> dict[str, Any]:
        if self.api_url:
            return self._request("POST", "/work-packages/validate", package)
        from kship.models import IntegratedWorkPackage

        return plain(self.service.validate_work_package(IntegratedWorkPackage.model_validate(package)))

    def run(self, request: dict[str, Any]) -> dict[str, Any]:
        if self.api_url:
            return self._request("POST", "/runs", request)
        from kship.models.runtime import RunRequest

        return plain(asyncio.run(self.service.run(RunRequest.model_validate(request))))

    def list_reviews(self) -> list[dict[str, Any]]:
        return self._request("GET", "/reviews") if self.api_url else plain(self.service.list_reviews())
