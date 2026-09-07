"""Working adapter for pre-integrated demo JSON; no original drawing parser."""
from pathlib import Path

from kship.models import IntegratedWorkPackage


class SampleJSONAdapter:
    def load(self, path: str | Path) -> IntegratedWorkPackage:
        return self.loads(Path(path).read_text(encoding="utf-8-sig"))

    def loads(self, content: str | bytes) -> IntegratedWorkPackage:
        return IntegratedWorkPackage.model_validate_json(content)

    def dump(self, work_package: IntegratedWorkPackage, path: str | Path) -> None:
        """Serialize all relations and provenance without flattening layers."""
        Path(path).write_text(work_package.model_dump_json(indent=2) + "\n", encoding="utf-8")
