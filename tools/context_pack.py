from pathlib import Path
from typing import Any

from tools.registry_loader import SemanticRegistry


def build_context_pack(
    registry_root: Path | str,
    tables: list[str],
    metrics: list[str] | None = None,
    joins: list[str] | None = None,
    hive_metadata: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    registry = SemanticRegistry(registry_root)
    hive_metadata = hive_metadata or {}
    warnings: list[str] = []
    table_entries = []
    metric_entries = []
    join_entries = []

    for table_name in tables:
        table = registry.get_table(table_name)
        if table is None:
            warnings.append(f"Missing table semantic entry: {table_name}")
            continue
        if table_name in hive_metadata:
            table = {**table, "hive_metadata": hive_metadata[table_name]}
        table_entries.append(table)
        warnings.extend(table.get("warnings", []))

    for metric_name in metrics or []:
        metric = registry.get_metric(metric_name)
        if metric is None:
            warnings.append(f"Missing metric semantic entry: {metric_name}")
            continue
        metric_entries.append(metric)
        warnings.extend(metric.get("warnings", []))

    for join_name in joins or []:
        join = registry.get_join(join_name)
        if join is None:
            warnings.append(f"Missing join semantic entry: {join_name}")
            continue
        join_entries.append(join)
        warnings.extend(join.get("warnings", []))

    return {
        "tables": table_entries,
        "metrics": metric_entries,
        "joins": join_entries,
        "examples": registry.list_examples(),
        "warnings": warnings,
    }
