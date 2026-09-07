from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from input_adapters import SampleJSONAdapter
from kship.models import EngineeringProfile, IntegratedWorkPackage, RequirementCard
from scripts.seed_demo import seed_demo


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def package_data():
    return json.loads((ROOT / "data/work_packages/WP-A.json").read_text(encoding="utf-8"))


def test_integrated_package_is_three_separate_layers_and_roundtrips(package_data):
    package = IntegratedWorkPackage.model_validate(package_data)
    copy = IntegratedWorkPackage.model_validate_json(package.model_dump_json())
    assert copy.model_dump() == package.model_dump()
    assert package.ship_objects[0].object_id == "WELD-301"
    assert "work_sequence" not in type(package.ship_objects[0]).model_fields
    assert package.object_work_scopes[0].work_sequence
    assert package.ship_objects[0].field_provenance["material"][0].document_id == "DEMO-A-BOM"


@pytest.mark.parametrize("mutation", ["revision", "duplicate_document", "source_link", "scope_link", "object_link", "provenance", "provenance_field", "source_checksum"])
def test_work_package_rejects_invalid_revisions_relations_and_provenance(package_data, mutation):
    data = deepcopy(package_data)
    if mutation == "revision":
        data["revision"] = "  "
    elif mutation == "duplicate_document":
        data["source_documents"].append(data["source_documents"][0])
    elif mutation == "source_link":
        data["ship_objects"][0]["source_links"].append("MISSING")
    elif mutation == "scope_link":
        data["ship_objects"][0]["work_scope_ids"] = ["MISSING"]
    elif mutation == "object_link":
        data["object_work_scopes"][0]["object_ids"] = ["PIPE-101"]
    elif mutation == "provenance":
        data["ship_objects"][0]["field_provenance"]["material"][0]["document_id"] = "MISSING"
    elif mutation == "provenance_field":
        data["ship_objects"][0]["field_provenance"]["personal_skill"] = data["ship_objects"][0]["field_provenance"]["material"]
    elif mutation == "source_checksum":
        data["source_documents"][0]["checksum"] = "unverifiable"
    with pytest.raises(ValidationError):
        IntegratedWorkPackage.model_validate(data)


def test_profile_has_only_organizational_roles_and_forbids_personal_fields():
    data = json.loads((ROOT / "data/profiles/KR-COMMERCIAL.json").read_text(encoding="utf-8"))
    assert EngineeringProfile.model_validate(data).profile_role.value == "BASELINE"
    for key in ["worker_id", "experience", "skill_level", "work_habits", "personal_profile"]:
        bad = deepcopy(data)
        bad[key] = "must not exist"
        with pytest.raises(ValidationError):
            EngineeringProfile.model_validate(bad)
    data["profile_role"] = "WORKER"
    with pytest.raises(ValidationError):
        EngineeringProfile.model_validate(data)


def test_source_checksums_match_seeded_files(package_data):
    for source in package_data["source_documents"]:
        path = ROOT / source["source_uri"]
        assert source["checksum"] == "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def test_demo_requirement_evidence_is_resolvable_and_marked_fictional():
    records = json.loads((ROOT / "data/requirements/demo_mock.json").read_text(encoding="utf-8"))
    cards = [RequirementCard.model_validate(row) for row in records]
    assert len({card.requirement_id for card in cards}) == len(cards)
    for card in cards:
        assert card.source_type.value == "DEMO_MOCK"
        assert card.source_page and card.source_clause and card.version and card.effective_date
        text = (ROOT / card.source_url).read_text(encoding="utf-8")
        assert card.requirement_id in text
        assert "DEMO_MOCK" in text
        assert all(getattr(card.before_during_after_actions, step) for step in ["before", "during", "after"])
    with pytest.raises(ValidationError):
        cards[0].requirement_id = "RENAMED-EVIDENCE"


def test_json_adapter_preserves_provenance(tmp_path):
    adapter = SampleJSONAdapter()
    original = adapter.load(ROOT / "data/work_packages/WP-B.json")
    adapter.dump(original, tmp_path / "work-package.json")
    assert adapter.load(tmp_path / "work-package.json") == original


def test_seed_is_deterministic_and_has_both_scenarios(tmp_path):
    first = seed_demo(tmp_path)
    first_bytes = {str(p.relative_to(tmp_path)): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    assert first == seed_demo(tmp_path)
    second_bytes = {str(p.relative_to(tmp_path)): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    assert first_bytes == second_bytes
    assert first["work_packages"] == 2 and first["profiles"] == 4
    b = SampleJSONAdapter().load(tmp_path / "data/work_packages/WP-B.json")
    assert {obj.object_id for obj in b.ship_objects} == {"PIPE-101", "WELD-301", "DETECTOR-401"}
