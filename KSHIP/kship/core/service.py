"""Shared service behind the CLI, FastAPI, and local Streamlit modes."""
from __future__ import annotations
import json
import hashlib
import os
from pathlib import Path
from dotenv import load_dotenv
from kship.models import EngineeringProfile, IntegratedWorkPackage, RequirementCard
from kship.models.runtime import RunRequest
from kship.retrieval import RetrievalService, RetrievalRequest
from kship.storage import RunStore


class KshipService:
    def __init__(self, data_dir: Path | str | None = None, plugins=None, store_path: Path | None = None):
        self.root = Path(__file__).resolve().parents[2]
        load_dotenv(self.root / ".env", override=False)
        self.data_dir = Path(data_dir or os.getenv("KSHIP_DATA_DIR", self.root / "data")).resolve()
        self.packages = {p.work_package_id:p for p in self._read("work_packages", IntegratedWorkPackage)}
        self.profiles = {p.profile_id:p for p in self._read("profiles", EngineeringProfile)}
        self.cards = {}
        for path in sorted((self.data_dir / "requirements").glob("*.json")):
            payload = json.loads(path.read_text(encoding="utf-8-sig"))
            for item in payload if isinstance(payload, list) else payload.get("requirements", [payload]):
                card = RequirementCard.model_validate(item)
                if card.requirement_id in self.cards:
                    raise ValueError(f"duplicate requirement ID {card.requirement_id}")
                self.cards[card.requirement_id] = card
        self.retriever = RetrievalService(self.data_dir.parent)
        self.plugins = plugins
        self.store = RunStore(store_path or self.data_dir / "runs" / "runs.sqlite3")
        from kship.graph.workflow import build_graph
        self.graph = build_graph(self)

    def _read(self, directory, model):
        return [model.model_validate_json(p.read_text(encoding="utf-8-sig")) for p in sorted((self.data_dir / directory).glob("*.json"))]

    def list_work_packages(self):
        return [x.model_copy(deep=True) for x in self.packages.values()]

    def get_work_package(self, work_package_id):
        return self.packages[work_package_id].model_copy(deep=True)

    def list_profiles(self):
        return [x.model_copy(deep=True) for x in self.profiles.values()]

    def get_object(self, object_id, work_package_id=None):
        packages = [self.get_work_package(work_package_id)] if work_package_id else self.list_work_packages()
        hits = [obj for package in packages for obj in package.ship_objects if obj.object_id == object_id]
        if not hits:
            raise KeyError(object_id)
        if len(hits) > 1:
            raise ValueError("같은 Object ID가 여러 작업 묶음에 있습니다. work_package_id를 지정하세요.")
        return hits[0]

    def get_work_scope(self, work_scope_id):
        hits = [scope for package in self.list_work_packages() for scope in package.object_work_scopes if scope.work_scope_id == work_scope_id]
        if not hits:
            raise KeyError(work_scope_id)
        if len(hits) > 1:
            raise ValueError("ambiguous work scope ID")
        return hits[0]

    def validate_work_package(self, package):
        package = IntegratedWorkPackage.model_validate(package)
        warnings = list(package.unresolved_source_conflicts)
        for obj in package.ship_objects:
            if obj.entity_link_confidence < .85:
                warnings.append(f"{obj.object_id}: 낮은 entity-link confidence")
            for field in ("material", "dimensions", "location"):
                if not obj.field_provenance.get(field):
                    warnings.append(f"{obj.object_id}: {field} source provenance missing")
        for ref in package.source_documents:
            if ref.verification_status not in {"VERIFIED", "DEMO_VERIFIED"}:
                warnings.append(f"{ref.document_id}: source not verified ({ref.verification_status})")
            # Never fetch uploaded source URIs or read arbitrary local paths.
            uri = ref.source_uri.replace("\\", "/")
            if uri.startswith(("http://", "https://")):
                warnings.append(f"{ref.document_id}: remote source checksum not locally verified")
                continue
            source = (self.data_dir.parent / uri).resolve()
            if not source.is_relative_to(self.data_dir):
                warnings.append(f"{ref.document_id}: source path outside data directory")
            elif not source.is_file():
                warnings.append(f"{ref.document_id}: source document missing")
            elif hashlib.sha256(source.read_bytes()).hexdigest() != ref.checksum.removeprefix("sha256:").lower():
                warnings.append(f"{ref.document_id}: source checksum mismatch; document changed")
        for field in ("ship_type", "fuel", "flag", "class_society", "customer", "contract_or_work_item"):
            if not getattr(package.project_context, field).strip():
                warnings.append(f"Project Context {field} missing")
        for profile_id in (package.baseline_profile_id, package.target_profile_id):
            if profile_id not in self.profiles:
                warnings.append(f"Unknown profile {profile_id}; explicit registered profile selection required")
        return {"valid":True,"errors":[],"warnings":warnings}

    def retrieve(self, request: RetrievalRequest):
        return self.retriever.retrieve(**request.model_dump())

    async def run(self, request: RunRequest):
        request = RunRequest.model_validate(request)
        state = await self.graph.ainvoke({"request":request,"contributions":[],"analyzer_states":[],"warnings":[]})
        return state["result"]

    def get_run(self, run_id):
        return self.store.get(run_id)

    def list_reviews(self):
        return self.store.reviews()
