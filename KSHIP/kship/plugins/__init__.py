"""Independent idea modules. Contributions are proposals, never source authority.

Pass plugin instances to ``execute_plugins`` to register in-process modules.
Async modules are preferred. Synchronous ``analyze`` methods run in worker threads;
timing out stops waiting but cannot forcibly terminate Python code in that thread.
Such modules must be side-effect free and implement their own cancellation when
they perform long-running I/O. HTTP modules should enforce server-side deadlines.
"""

from __future__ import annotations

import asyncio
import inspect
import os
import time
from typing import Protocol, Sequence, runtime_checkable
from urllib.parse import urlparse

import httpx

from kship.models import ActionGroup, AnalysisContribution, AnalysisTask, ChangeKind, DecisionStatus, DifferenceResult, Severity


@runtime_checkable
class AnalysisPlugin(Protocol):
    contributor_id: str

    async def analyze(self, task: AnalysisTask) -> AnalysisContribution:
        """Return proposals with evidence IDs; graph reconciliation verifies them."""
        ...


class SampleChecklistPlugin:
    """A deliberately unsourced teammate idea exercises the evidence gate."""

    contributor_id = "sample_checklist"

    async def analyze(self, task: AnalysisTask) -> AnalysisContribution:
        proposal = DifferenceResult(
            difference_id=f"{task.run_id}-plugin-checklist",
            work_package_id=task.work_package_id,
            object_id=task.ship_object.object_id,
            work_scope_id=task.work_scope.work_scope_id,
            field_or_topic="TEAM_HANDOVER_CHECKLIST_IDEA",
            baseline_value_or_requirement="승인 문서 연결 전",
            target_value_or_requirement="팀원 제안: 프로젝트 인계 체크리스트 검토",
            difference_summary="팀원 모듈이 인계 체크리스트 검토 아이디어를 제안했습니다.",
            why_it_matters="이 제안에는 규격 근거가 연결되지 않았으므로 작업 요구사항으로 확정할 수 없습니다.",
            decision_status=DecisionStatus.HUMAN_REVIEW_REQUIRED,
            change_kind=ChangeKind.NEW,
            severity=Severity.YELLOW,
            worker_impact="Engineer가 적용 문서와 근거를 확인할 때까지 작업 행동으로 채택하지 않습니다.",
            before_during_after_actions=ActionGroup(),
            confidence=0.25,
            analyzer_contributions=[self.contributor_id],
            human_review_reason="외부 아이디어에 검증된 evidence가 없습니다. 근거 연결과 Engineer 검토가 필요합니다.",
        )
        return AnalysisContribution(
            contributor_id=self.contributor_id,
            proposed_differences=[proposal],
            confidence=0.25,
            missing_data=["검증된 Requirement Card 및 source citation"],
            warnings=["팀원 아이디어는 규격 근거가 아닙니다. Evidence 검증 전 확정 Guidance에 사용하지 마세요."],
        )


class HTTPAnalysisPlugin:
    """POST AnalysisTask JSON to an explicitly configured teammate module URL."""

    contributor_id = "http"

    def __init__(self, url: str, timeout_seconds: float = 2.0):
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("KSHIP_HTTP_PLUGIN_URL must be an explicit http(s) endpoint")
        if parsed.username or parsed.password:
            raise ValueError("HTTP plugin URL must not contain credentials")
        if timeout_seconds <= 0:
            raise ValueError("HTTP plugin timeout must be positive")
        self.url = url
        self.timeout_seconds = timeout_seconds

    async def analyze(self, task: AnalysisTask) -> AnalysisContribution:
        async with httpx.AsyncClient(timeout=self.timeout_seconds, follow_redirects=False) as client:
            response = await client.post(self.url, json=task.model_dump(mode="json"))
            response.raise_for_status()
            return AnalysisContribution.model_validate(response.json())


class _ConfigurationErrorPlugin:
    """Surface a bad module configuration without killing other analyzers."""

    def __init__(self, contributor_id: str, error: str):
        self.contributor_id = contributor_id
        self.error = error

    async def analyze(self, task: AnalysisTask) -> AnalysisContribution:
        return AnalysisContribution(contributor_id=self.contributor_id, errors=[self.error])


def configured_plugins() -> list[AnalysisPlugin]:
    """Empty KSHIP_ENABLED_PLUGINS disables all plugins; default is sample_checklist."""
    names = list(dict.fromkeys(name.strip() for name in os.getenv("KSHIP_ENABLED_PLUGINS", "sample_checklist").split(",") if name.strip()))
    plugins: list[AnalysisPlugin] = []
    for name in names:
        if name == "sample_checklist":
            plugins.append(SampleChecklistPlugin())
        elif name == "http":
            url = os.getenv("KSHIP_HTTP_PLUGIN_URL", "").strip()
            try:
                plugins.append(HTTPAnalysisPlugin(url))
            except ValueError as exc:
                plugins.append(_ConfigurationErrorPlugin("http", str(exc)))
        else:
            plugins.append(_ConfigurationErrorPlugin(name, f"Unknown plugin '{name}'; register an in-process instance or use sample_checklist/http"))
    return plugins


async def _invoke(plugin: AnalysisPlugin, task: AnalysisTask):
    if inspect.iscoroutinefunction(plugin.analyze):
        return await plugin.analyze(task)
    # Synchronous modules run outside the graph's event loop. Some wrappers return
    # awaitables even though their method is not declared ``async def``.
    value = await asyncio.to_thread(plugin.analyze, task)
    return await value if inspect.isawaitable(value) else value


async def execute_plugins(task: AnalysisTask, plugins: Sequence[AnalysisPlugin] | None = None, timeout_seconds: float = 2.0) -> list[AnalysisContribution]:
    if timeout_seconds <= 0:
        raise ValueError("Plugin timeout must be positive")
    selected = list(configured_plugins() if plugins is None else plugins)

    async def one(plugin: AnalysisPlugin) -> AnalysisContribution:
        configured_id = str(getattr(plugin, "contributor_id", type(plugin).__name__))
        contributor_id = f"external:{configured_id}"
        started = time.perf_counter()
        try:
            # Isolate mutable data too: a module cannot rewrite the main graph's
            # object, selected profile or another module's input in place.
            output = await asyncio.wait_for(_invoke(plugin, task.model_copy(deep=True)), timeout=timeout_seconds)
            # Dump even existing instances so model_construct/unchecked copies
            # cannot bypass the plugin boundary's schema validation.
            contribution = AnalysisContribution.model_validate(output.model_dump(mode="python") if isinstance(output, AnalysisContribution) else output)
            if contribution.contributor_id != configured_id:
                contribution.warnings.append("Contributor identity was normalized to the configured module; claims still require independent evidence validation.")
            # The configured module's trust namespace is authoritative. A module
            # cannot impersonate a deterministic analyzer through its response.
            contribution.contributor_id = contributor_id
            for proposal in contribution.proposed_differences:
                proposal.analyzer_contributions = [contributor_id]
                proposal.decision_status = DecisionStatus.HUMAN_REVIEW_REQUIRED
                reason = "외부 모듈 제안은 연결된 근거의 유무와 무관하게 Engineer Review가 필요합니다."
                proposal.human_review_reason = f"{reason} {proposal.human_review_reason or ''}".strip()
        except asyncio.TimeoutError:
            contribution = AnalysisContribution(contributor_id=contributor_id, errors=[f"Plugin timed out after {timeout_seconds:g} seconds"], warnings=["부분 결과로 계속 실행합니다. 시간 초과 모듈 의견은 최종 판정에 사용하지 않습니다."])
        except Exception as exc:
            # Avoid leaking remote response bodies, URLs or credentials in UI/log data.
            contribution = AnalysisContribution(contributor_id=contributor_id, errors=[f"Plugin failed: {type(exc).__name__}"], warnings=["부분 결과로 계속 실행합니다. 실패 모듈 의견은 최종 판정에 사용하지 않습니다."])
        contribution.elapsed_ms = (time.perf_counter() - started) * 1000
        return contribution

    return list(await asyncio.gather(*(one(plugin) for plugin in selected)))


__all__ = ["AnalysisPlugin", "SampleChecklistPlugin", "HTTPAnalysisPlugin", "configured_plugins", "execute_plugins"]
