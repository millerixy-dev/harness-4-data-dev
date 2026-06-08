from pathlib import Path
from typing import Any

import yaml


def write_metric_patch(
    output_dir: Path | str,
    name: str,
    expression: str,
    source_table: str,
    warnings: list[str] | None = None,
) -> Path:
    payload = {
        "review_required": True,
        "metric": name,
        "expression": expression,
        "source_table": source_table,
        "warnings": warnings or [],
    }
    return _write_yaml(Path(output_dir) / f"metric_{name}.yaml", payload)


def write_table_patch(
    output_dir: Path | str,
    table: str,
    grain: str,
    partition_field: str,
) -> Path:
    payload = {
        "review_required": True,
        "table": table,
        "grain": grain,
        "partition": {"field": partition_field},
    }
    return _write_yaml(Path(output_dir) / f"table_{table}.yaml", payload)


def _write_yaml(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path
