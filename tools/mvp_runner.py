import json
from pathlib import Path

import yaml

from integrations.zeppelin_client import ZeppelinClient
from tools.context_pack import build_context_pack
from tools.etl_workflow import generate_etl_plan, infer_intent, render_sql_artifacts
from tools.run_artifacts import Run, create_run, write_final_summary
from tools.scheduler_draft import write_dolphinscheduler_draft
from tools.semantic_patch import write_table_patch
from validation.sql_validator import validate_sql


def run_daily_metric_mvp(
    runs_root: Path | str,
    registry_root: Path | str,
    request: str,
    source_table: str,
    target_table: str,
    metric: str,
    upstream_task_map: dict[str, str],
) -> Run:
    run = create_run(runs_root, slug=target_table, request=request)
    intent = infer_intent(request, known_tables=[source_table], known_metrics=[metric])
    context_pack = build_context_pack(registry_root, tables=[source_table], metrics=[metric])
    metric_entry = context_pack["metrics"][0]
    table_entry = context_pack["tables"][0]
    partition_field = table_entry["partition"]["field"]
    etl_plan = generate_etl_plan(intent, context_pack)
    sql_artifacts = render_sql_artifacts(
        source_table=source_table,
        target_table=target_table,
        metric_name=metric,
        metric_expression=metric_entry["expression"],
        partition_field=partition_field,
    )

    (run.path / "intent.yaml").write_text(yaml.safe_dump(intent, sort_keys=False), encoding="utf-8")
    (run.path / "context_pack.yaml").write_text(yaml.safe_dump(context_pack, sort_keys=False, allow_unicode=True), encoding="utf-8")
    (run.path / "etl_plan.md").write_text(etl_plan, encoding="utf-8")
    for filename, sql in sql_artifacts.items():
        (run.path / "sql" / filename).write_text(sql, encoding="utf-8")

    validation = validate_sql(
        sql_artifacts["03_insert_target_partition.sql"],
        large_tables={source_table: partition_field},
        known_metrics={metric},
    )
    (run.path / "validation" / "static_validation.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    if validation["passed"]:
        ZeppelinClient(mode="stub").execute_sql(
            sql_artifacts["01_probe_source.sql"],
            run_id=run.run_id,
            output_path=run.path / "validation" / "zeppelin_probe_output.json",
        )

    write_dolphinscheduler_draft(
        output_dir=run.path / "scheduler",
        task_name=target_table,
        sql_entrypoint="sql/03_insert_target_partition.sql",
        source_tables=[source_table],
        upstream_task_map=upstream_task_map,
    )
    write_table_patch(
        run.path / "semantic_patch",
        table=target_table,
        grain="one row per bizdate",
        partition_field=partition_field,
    )
    write_final_summary(
        run.path,
        sql_files=[f"sql/{filename}" for filename in sql_artifacts],
        warnings=context_pack["warnings"] + validation["warnings"],
    )
    return run
