from pathlib import Path
from typing import Any

import yaml


class SemanticRegistry:
    def __init__(self, root: Path | str):
        self.root = Path(root)

    def get_table(self, table_name: str) -> dict[str, Any] | None:
        return self._load_named("tables", table_name)

    def get_metric(self, metric_name: str) -> dict[str, Any] | None:
        return self._load_named("metrics", metric_name)

    def get_join(self, join_name: str) -> dict[str, Any] | None:
        return self._load_named("joins", join_name)

    def list_examples(self) -> list[dict[str, Any]]:
        examples_dir = self.root / "examples"
        if not examples_dir.exists():
            return []
        return [yaml.safe_load(path.read_text(encoding="utf-8")) for path in sorted(examples_dir.glob("*.yaml"))]

    def _load_named(self, directory: str, name: str) -> dict[str, Any] | None:
        path = self.root / directory / f"{name}.yaml"
        if not path.exists():
            return None
        return yaml.safe_load(path.read_text(encoding="utf-8"))
