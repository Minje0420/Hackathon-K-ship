import os
from types import SimpleNamespace
import pytest
from kship.llm import GuidanceOutput, GuidanceProvider, validate_grounding
from kship.models import AnalysisTask
from kship.core.service import KshipService


def test_unknown_citation_and_invented_numeric_rejected():
    payload={"requirements":[{"requirement_id":"known","text":"65 degC"}]}
    with pytest.raises(ValueError,match="numeric"):
        validate_grounding(GuidanceOutput(summary="90 degC로 진행",evidence_ids=["known"]),payload)
    with pytest.raises(ValueError,match="evidence"):
        validate_grounding(GuidanceOutput(summary="검토",evidence_ids=["invented"]),payload)
    with pytest.raises(ValueError,match="numeric"):
        validate_grounding(GuidanceOutput(summary="전류65A로 진행",evidence_ids=["known"]),payload)


def inputs(tmp_path):
    service=KshipService(store_path=tmp_path/"runs.sqlite3")
    package=service.get_work_package("WP-A")
    obj=next(o for o in package.ship_objects if o.object_id=="WELD-301")
    scope=next(s for s in package.object_work_scopes if s.work_scope_id==obj.work_scope_ids[0])
    task=AnalysisTask(run_id="test",work_package_id="WP-A",ship_object=obj,work_scope=scope,project_context=package.project_context,
        baseline_engineering_profile=service.profiles[package.baseline_profile_id],target_engineering_profile=service.profiles[package.target_profile_id])
    card=next(c for c in service.cards.values() if c.profile_ids==["US-NAVY-MRO"] and c.topic=="preheat_temperature")
    return task,card


@pytest.mark.parametrize("provider",["openai","openai_compatible"])
async def test_both_sdk_paths_validate_structured_output(tmp_path,monkeypatch,provider):
    task,card=inputs(tmp_path)
    calls=[]
    output=GuidanceOutput(summary="작업 전 근거와 Hold Point를 Engineer/QA에게 확인하세요.",evidence_ids=[card.requirement_id])
    class Client:
        def __init__(self,**kwargs):
            self.responses=SimpleNamespace(parse=self.parse)
            self.chat=SimpleNamespace(completions=SimpleNamespace(create=self.create))
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def parse(self,**kwargs):
            calls.append(kwargs)
            assert kwargs["store"] is False
            return SimpleNamespace(output_parsed=output)
        async def create(self,**kwargs):
            calls.append(kwargs)
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=output.model_dump_json()))])
    monkeypatch.setattr("openai.AsyncOpenAI",Client)
    monkeypatch.setenv("OPENAI_API_KEY","fake-test-key")
    monkeypatch.setenv("KSHIP_LLM_BASE_URL","http://localhost:9999/v1")
    brief,warnings=await GuidanceProvider(provider).generate(task,[],[card],[])
    assert brief.llm_provider==provider and brief.summary==output.summary and not warnings
    assert len(calls)==1


async def test_missing_key_offline_fallback(tmp_path,monkeypatch):
    task,card=inputs(tmp_path)
    monkeypatch.delenv("OPENAI_API_KEY",raising=False)
    monkeypatch.delenv("KSHIP_LLM_API_KEY",raising=False)
    brief,warnings=await GuidanceProvider("openai").generate(task,[],[card],[])
    assert brief.llm_provider=="offline" and warnings


async def test_invalid_online_output_retries_then_offline(tmp_path,monkeypatch):
    task,card=inputs(tmp_path)
    attempts=[]
    class Client:
        def __init__(self,**kwargs):self.responses=SimpleNamespace(parse=self.parse)
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def parse(self,**kwargs):
            attempts.append(1)
            return SimpleNamespace(output_parsed=GuidanceOutput(summary="전류65A",evidence_ids=[card.requirement_id]))
    monkeypatch.setattr("openai.AsyncOpenAI",Client)
    monkeypatch.setenv("OPENAI_API_KEY","fake-test-key")
    brief,warnings=await GuidanceProvider("openai").generate(task,[],[card],[])
    assert len(attempts)==2
    assert brief.llm_provider=="offline" and "retry" in warnings[0]


@pytest.mark.online
@pytest.mark.skipif(os.getenv("KSHIP_TEST_ONLINE")!="1" or not (os.getenv("OPENAI_API_KEY") or os.getenv("KSHIP_LLM_API_KEY")),reason="Explicit KSHIP_TEST_ONLINE=1 and API key required")
async def test_opt_in_real_provider(tmp_path):
    task,card=inputs(tmp_path)
    brief,warnings=await GuidanceProvider(os.getenv("KSHIP_LLM_PROVIDER","openai")).generate(task,[],[card],[])
    assert brief.llm_provider!="offline",warnings
