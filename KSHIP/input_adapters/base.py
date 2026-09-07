"""Stable contract for upstream document extraction and entity reconciliation."""
from pathlib import Path
from typing import Protocol, runtime_checkable

from pydantic import Field

from kship.models import DocumentType, IntegratedWorkPackage, ProjectContext, StrictModel


class SourceInput(StrictModel):
    path: Path
    document_id: str = Field(min_length=1)
    document_type: DocumentType
    revision: str = Field(min_length=1)


@runtime_checkable
class FutureInputAdapter(Protocol):
    """Produce validated integrated data with source checksums and provenance.

    Implementations must retain unresolved source conflicts and confidence, keep
    physical objects separate from work scopes, and never invent absent values.
    Baseline and target profile selection remains an explicit downstream choice.
    """

    def integrate(self, sources: list[SourceInput], project_context: ProjectContext,
                  baseline_profile_id: str, target_profile_id: str) -> IntegratedWorkPackage:
        ...
