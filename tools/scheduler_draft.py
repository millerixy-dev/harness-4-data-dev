from pathlib import Path

import yaml


def write_dolphinscheduler_draft(
    output_dir: Path | str,
    task_name: str,
    sql_entrypoint: str,
    source_tables: list[str],
    upstream_task_map: dict[str, str],
    owner: str = "TODO",
) -> Path:
    upstream_dependencies = []
    warnings = []
    for source_table in source_tables:
        upstream_task = upstream_task_map.get(source_table)
        if upstream_task:
            upstream_dependencies.append(upstream_task)
        else:
            warnings.append(f"No upstream task mapping found for source table: {source_table}")

    payload = {
        "task_name": task_name,
        "owner": owner,
        "bizdate_param": "${bizdate}",
        "upstream_dependencies": upstream_dependencies,
        "retry_policy": {"retries": 1, "interval_minutes": 5},
        "sql_entrypoint": sql_entrypoint,
        "publish": False,
        "warnings": warnings,
    }
    path = Path(output_dir) / "dolphinscheduler_task.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path
