import re
from typing import Any


def infer_intent(request: str, known_tables: list[str], known_metrics: list[str]) -> dict[str, Any]:
    request_lower = request.lower()
    source_tables = [table for table in known_tables if table.lower() in request_lower]
    metrics = [metric for metric in known_metrics if metric.lower() in request_lower]
    target_match = re.search(r"\binto\s+([a-zA-Z_][\w.]*)", request, re.IGNORECASE)
    return {
        "task_type": "hive_etl",
        "source_tables": source_tables,
        "target_table": target_match.group(1) if target_match else "",
        "metrics": metrics,
        "time_semantics": {"bizdate": "${bizdate}"},
    }


def generate_etl_plan(intent: dict[str, Any], context_pack: dict[str, Any]) -> str:
    metric_lines = [f"- {metric['metric']}: {metric.get('expression', '')}" for metric in context_pack.get("metrics", [])]
    table_lines = [f"- {table['table']} partition={table.get('partition', {}).get('field', '')}" for table in context_pack.get("tables", [])]
    warning_lines = [f"- {warning}" for warning in context_pack.get("warnings", [])]
    return (
        "# ETL Plan\n\n"
        "## Sources\n"
        + "\n".join(table_lines)
        + "\n\n## Target\n"
        + intent.get("target_table", "")
        + "\n\n## Metrics\n"
        + "\n".join(metric_lines)
        + "\n\n## Warnings\n"
        + "\n".join(warning_lines)
        + "\n"
    )


def render_sql_artifacts(
    source_table: str,
    target_table: str,
    metric_name: str,
    metric_expression: str,
    partition_field: str,
) -> dict[str, str]:
    return {
        "01_probe_source.sql": f"SELECT *\nFROM {source_table}\nWHERE {partition_field} = '${{bizdate}}'\nLIMIT 100;\n",
        "02_create_target_table.sql": (
            f"CREATE TABLE IF NOT EXISTS {target_table} (\n"
            f"    {metric_name} BIGINT\n"
            f")\nPARTITIONED BY ({partition_field} STRING);\n"
        ),
        "03_insert_target_partition.sql": (
            f"INSERT OVERWRITE TABLE {target_table} PARTITION ({partition_field} = '${{bizdate}}')\n"
            f"SELECT\n"
            f"    {metric_expression} AS {metric_name}\n"
            f"FROM {source_table}\n"
            f"WHERE {partition_field} = '${{bizdate}}';\n"
        ),
        "04_validate_result.sql": f"SELECT COUNT(*) AS row_cnt\nFROM {target_table}\nWHERE {partition_field} = '${{bizdate}}';\n",
        "05_reconcile.sql": (
            f"SELECT\n"
            f"    '{source_table}' AS source_table,\n"
            f"    COUNT(*) AS source_rows\n"
            f"FROM {source_table}\n"
            f"WHERE {partition_field} = '${{bizdate}}';\n"
        ),
    }
