import re
from typing import Any

DANGEROUS_OPERATIONS = {"drop", "alter", "delete", "update"}


def validate_sql(
    sql: str,
    large_tables: dict[str, str],
    known_metrics: set[str] | None = None,
) -> dict[str, Any]:
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    normalized = re.sub(r"\s+", " ", sql.strip()).lower()

    first_token = normalized.split(" ", 1)[0] if normalized else ""
    if first_token in DANGEROUS_OPERATIONS:
        errors.append({"type": "dangerous_operation", "operation": first_token.upper()})

    if re.search(r"\bjoin\s+[\w.]+(?:\s|$)(?!.*\b(on|using)\b)", normalized):
        errors.append({"type": "join_without_condition"})

    for table, partition_field in large_tables.items():
        table_pattern = rf"\b(from|join)\s+{re.escape(table.lower())}\b"
        partition_pattern = rf"\b{re.escape(partition_field.lower())}\s*="
        if re.search(table_pattern, normalized) and not re.search(partition_pattern, normalized):
            errors.append({"type": "missing_partition_filter", "table": table, "partition_field": partition_field})

    for alias in re.findall(r"\bas\s+([a-zA-Z_][\w]*)", sql, flags=re.IGNORECASE):
        if known_metrics is not None and alias not in known_metrics and re.search(r"count\s*\(", sql, re.IGNORECASE):
            warnings.append({"type": "unknown_metric", "metric": alias})

    return {
        "passed": not errors,
        "errors": errors,
        "warnings": warnings,
        "suggested_repairs": [],
    }
