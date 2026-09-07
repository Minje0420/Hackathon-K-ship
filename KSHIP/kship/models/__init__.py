"""Validated domain contracts for the KSHIP evidence-first demo."""
from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True,
                              str_strip_whitespace=True, allow_inf_nan=False)


class DocumentType(str, Enum):
    PID = "PID"
    PIPING_ISOMETRIC = "PIPING_ISOMETRIC"
    WPS = "WPS"
    BOM = "BOM"
    MTO = "MTO"
    SOP = "SOP"
    NDT = "NDT"
    REGULATION = "REGULATION"


class SourceType(str, Enum):
    PUBLIC_PRIMARY = "PUBLIC_PRIMARY"
    COMPANY_CONFIDENTIAL = "COMPANY_CONFIDENTIAL"
    DEMO_MOCK = "DEMO_MOCK"


class ProjectType(str, Enum):
    NEW_BUILD = "NEW_BUILD"
    MRO = "MRO"
    REPAIR = "REPAIR"


class ObjectType(str, Enum):
    PIPE = "PIPE"
    VALVE = "VALVE"
    WELD = "WELD"
    PLATE = "PLATE"
    EQUIPMENT = "EQUIPMENT"
    DETECTOR = "DETECTOR"


class TaskType(str, Enum):
    FIT_UP = "FIT_UP"
    WELDING = "WELDING"
    INSTALLATION = "INSTALLATION"
    INSPECTION = "INSPECTION"
    TEST = "TEST"
    COMMISSIONING = "COMMISSIONING"


class ProfileRole(str, Enum):
    BASELINE = "BASELINE"
    TARGET = "TARGET"


class DecisionStatus(str, Enum):
    EQUIVALENT = "EQUIVALENT"
    ADDITIONAL_REQUIREMENT = "ADDITIONAL_REQUIREMENT"
    CHANGED_REQUIREMENT = "CHANGED_REQUIREMENT"
    CONDITIONAL = "CONDITIONAL"
    CONFLICT = "CONFLICT"
    UNKNOWN = "UNKNOWN"
    HUMAN_REVIEW_REQUIRED = "HUMAN_REVIEW_REQUIRED"


class ChangeKind(str, Enum):
    SAME = "SAME"
    CHANGED = "CHANGED"
    NEW = "NEW"
    REMOVED = "REMOVED"


class Severity(str, Enum):
    RED = "RED"
    YELLOW = "YELLOW"
    BLUE = "BLUE"
    GREEN = "GREEN"


class Quantity(StrictModel):
    value: float
    unit: str = Field(min_length=1)


class FieldProvenance(StrictModel):
    document_id: str = Field(min_length=1)
    page_or_sheet: str = Field(min_length=1)
    table: str | None = None
    field: str | None = None
    extraction_method: str = "DEMO_PREINTEGRATED"
    confidence: float = Field(default=1.0, ge=0, le=1)


class SourceDocumentRef(StrictModel):
    document_id: str = Field(min_length=1, frozen=True)
    document_type: DocumentType
    title: str = Field(min_length=1)
    revision: str = Field(min_length=1)
    source_uri: str = Field(min_length=1)
    page_or_sheet: str = Field(min_length=1)
    extracted_at: AwareDatetime
    extraction_method: str = Field(min_length=1)
    source_type: SourceType
    checksum: str = Field(pattern=r"^(sha256:)?[0-9a-fA-F]{64}$")
    verification_status: str = Field(min_length=1)


class ProjectContext(StrictModel):
    project_id: str = Field(min_length=1)
    build_country: str
    customer_country: str
    company: str
    customer: str
    ship_type: str
    fuel: str
    cargo: str
    flag: str
    class_society: str
    project_type: ProjectType
    contract_or_work_item: str
    owner_spec: str
    yard_standard: str
    reference_date: date


class ShipObject(StrictModel):
    object_id: str = Field(min_length=1)
    object_type: ObjectType
    system: str
    tag: str
    line_id: str | None = None
    weld_id: str | None = None
    location: str
    connected_object_ids: list[str] = Field(default_factory=list)
    material: str
    dimensions: dict[str, Any] = Field(default_factory=dict)
    design_pressure: Quantity | None = None
    design_temperature: Quantity | None = None
    joint_type: str | None = None
    work_scope_ids: list[str] = Field(default_factory=list)
    source_links: list[str] = Field(default_factory=list)
    field_provenance: dict[str, list[FieldProvenance]] = Field(default_factory=dict)
    entity_link_confidence: float = Field(ge=0, le=1)


class ObjectWorkScope(StrictModel):
    work_scope_id: str = Field(min_length=1)
    object_ids: list[str] = Field(min_length=1)
    task_type: TaskType
    task_name: str
    current_method: str
    work_sequence: list[str] = Field(default_factory=list)
    welding_process: str | None = None
    wps_id: str | None = None
    filler_metal: str | None = None
    shielding_gas: str | None = None
    current_range: dict[str, Any] | None = None
    voltage_range: dict[str, Any] | None = None
    travel_speed_range: dict[str, Any] | None = None
    preheat_temperature: Quantity | None = None
    interpass_temperature: Quantity | None = None
    welding_position: str | None = None
    qualification_requirements: list[str] = Field(default_factory=list)
    inspection_methods: list[str] = Field(default_factory=list)
    inspection_extent: Quantity | None = None
    acceptance_criteria: list[str] = Field(default_factory=list)
    safety_requirements: list[str] = Field(default_factory=list)
    ppe_requirements: list[str] = Field(default_factory=list)
    hold_points: list[str] = Field(default_factory=list)
    evidence_requirements: list[str] = Field(default_factory=list)
    procedure_refs: list[str] = Field(default_factory=list)
    field_provenance: dict[str, list[FieldProvenance]] = Field(default_factory=dict)


class IntegratedWorkPackage(StrictModel):
    work_package_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    revision: str = Field(min_length=1)
    status: str = Field(min_length=1)
    project_context: ProjectContext
    baseline_profile_id: str = Field(min_length=1)
    target_profile_id: str = Field(min_length=1)
    source_documents: list[SourceDocumentRef] = Field(min_length=1)
    ship_objects: list[ShipObject] = Field(min_length=1)
    object_work_scopes: list[ObjectWorkScope] = Field(min_length=1)
    planned_tasks: list[str]
    existing_work_sequence: list[str]
    inspection_plan: list[str]
    safety_requirements: list[str]
    created_at: AwareDatetime
    updated_at: AwareDatetime
    extraction_status: str
    unresolved_source_conflicts: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_relationships(self) -> "IntegratedWorkPackage":
        if self.updated_at < self.created_at:
            raise ValueError("updated_at must not precede created_at")
        collections = ((self.source_documents, "document_id"), (self.ship_objects, "object_id"),
                       (self.object_work_scopes, "work_scope_id"))
        for items, key in collections:
            ids = [getattr(item, key) for item in items]
            if len(ids) != len(set(ids)):
                raise ValueError(f"duplicate {key}")
        docs = {x.document_id for x in self.source_documents}
        objects = {x.object_id: x for x in self.ship_objects}
        scopes = {x.work_scope_id: x for x in self.object_work_scopes}
        for obj in self.ship_objects:
            if not set(obj.connected_object_ids) <= objects.keys():
                raise ValueError(f"unknown connected object on {obj.object_id}")
            if not set(obj.source_links) <= docs:
                raise ValueError(f"unknown source document on {obj.object_id}")
            for scope_id in obj.work_scope_ids:
                if scope_id not in scopes or obj.object_id not in scopes[scope_id].object_ids:
                    raise ValueError(f"nonreciprocal work scope link on {obj.object_id}")
        for scope in self.object_work_scopes:
            for object_id in scope.object_ids:
                if object_id not in objects or scope.work_scope_id not in objects[object_id].work_scope_ids:
                    raise ValueError(f"nonreciprocal object link on {scope.work_scope_id}")
            if not set(scope.procedure_refs) <= docs:
                raise ValueError(f"unknown procedure reference on {scope.work_scope_id}")
        for entity in [*self.ship_objects, *self.object_work_scopes]:
            for field_name, refs in entity.field_provenance.items():
                if field_name not in type(entity).model_fields:
                    raise ValueError(f"unknown provenance field {field_name}")
                if not refs or any(ref.document_id not in docs for ref in refs):
                    raise ValueError(f"invalid provenance for {field_name}")
        return self


class EngineeringProfile(StrictModel):
    profile_id: str = Field(min_length=1)
    name: str
    profile_role: ProfileRole
    display_label: str
    applicable_context: dict[str, Any]
    standard_set: list[str]
    standard_precedence: list[str]
    unit_convention: dict[str, str]
    material_rules: dict[str, Any]
    pipe_size_rules: dict[str, Any]
    welding_rules: dict[str, Any]
    inspection_rules: dict[str, Any]
    safety_rules: dict[str, Any]
    approval_policy: dict[str, Any]
    versions: dict[str, str]
    effective_dates: dict[str, date]


class ActionGroup(StrictModel):
    before: list[str] = Field(default_factory=list)
    during: list[str] = Field(default_factory=list)
    after: list[str] = Field(default_factory=list)


class RequirementCard(StrictModel):
    requirement_id: str = Field(min_length=1, frozen=True)
    title: str
    applicable_context: dict[str, Any]
    object_types: list[ObjectType]
    condition: str
    requirement_text: str
    worker_action: str
    inspection_or_evidence: str
    safety_or_ppe: str
    hold_point: str | None = None
    source_document: str
    source_url: str
    source_clause: str | None = None
    source_page: str | None = None
    version: str | None = None
    effective_date: date | None = None
    source_type: SourceType
    extraction_method: str
    review_status: str
    profile_ids: list[str] = Field(default_factory=list)
    topic: str = "requirement"
    target_value: Any = None
    baseline_value: Any = None
    severity: Severity = Severity.YELLOW
    before_during_after_actions: ActionGroup = Field(default_factory=ActionGroup)
    process: str | None = None
    material: str | None = None


class SourceCitation(StrictModel):
    requirement_id: str
    source_document: str
    source_url: str = ""
    source_clause: str | None = None
    source_page: str | None = None
    version: str | None = None
    effective_date: date | None = None
    source_type: SourceType = SourceType.DEMO_MOCK
    review_status: str = "VERIFIED"


class DifferenceResult(StrictModel):
    difference_id: str
    work_package_id: str
    object_id: str
    work_scope_id: str | None = None
    field_or_topic: str
    baseline_value_or_requirement: Any
    target_value_or_requirement: Any
    difference_summary: str
    why_it_matters: str
    decision_status: DecisionStatus
    change_kind: ChangeKind
    severity: Severity
    worker_impact: str
    before_during_after_actions: ActionGroup = Field(default_factory=ActionGroup)
    required_evidence: list[str] = Field(default_factory=list)
    source_citations: list[SourceCitation] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0, le=1)
    analyzer_contributions: list[str] = Field(default_factory=list)
    human_review_reason: str | None = None


class AnalysisTask(StrictModel):
    run_id: str
    work_package_id: str
    ship_object: ShipObject
    work_scope: ObjectWorkScope
    project_context: ProjectContext
    baseline_engineering_profile: EngineeringProfile
    target_engineering_profile: EngineeringProfile
    source_documents: list[SourceDocumentRef] = Field(default_factory=list)
    retrieved_evidence_ids: list[str] = Field(default_factory=list)


class AnalysisContribution(StrictModel):
    contributor_id: str
    proposed_differences: list[DifferenceResult] = Field(default_factory=list)
    evidence_references: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0, le=1)
    missing_data: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    elapsed_ms: float = 0.0


__all__ = [name for name, obj in list(globals().items())
           if isinstance(obj, type) and obj.__module__ == __name__]
