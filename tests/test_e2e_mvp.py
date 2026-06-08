from pathlib import Path

import yaml

from tools.mvp_runner import run_daily_metric_mvp


def test_app_log_cleaning_mvp_produces_cleaning_sql(tmp_path: Path):
    registry_root = tmp_path / "semantic-registry"
    (registry_root / "tables").mkdir(parents=True)
    (registry_root / "metrics").mkdir()
    (registry_root / "joins").mkdir()
    (registry_root / "examples").mkdir()

    (registry_root / "tables" / "ods_app_event_log.yaml").write_text(
        """
table: ods_app_event_log
partition:
  field: dt
fields:
  user_id:
    meaning: app user id
  event_name:
    meaning: raw event name
warnings:
  - dt is ingestion date
""".strip(),
        encoding="utf-8",
    )
    (registry_root / "metrics" / "event_cnt.yaml").write_text(
        """
metric: event_cnt
expression: COUNT(1)
source_table: ods_app_event_log
""".strip(),
        encoding="utf-8",
    )

    run = run_daily_metric_mvp(
        runs_root=tmp_path / "runs",
        registry_root=registry_root,
        request="Clean app events from ods_app_event_log into dwd_app_event_di for bizdate ${bizdate}",
        source_table="ods_app_event_log",
        target_table="dwd_app_event_di",
        metric="event_cnt",
        upstream_task_map={"ods_app_event_log": "ods_app_event_log_daily"},
    )

    assert (run.path / "sql" / "03_insert_target_partition.sql").exists()
    insert_sql = (run.path / "sql" / "03_insert_target_partition.sql").read_text(encoding="utf-8")
    assert "FROM ods_app_event_log" in insert_sql
    assert "INSERT OVERWRITE TABLE dwd_app_event_di" in insert_sql
    assert (run.path / "validation" / "zeppelin_probe_output.json").exists()


def test_daily_metric_mvp_produces_expected_artifacts(tmp_path: Path):
    registry_root = tmp_path / "semantic-registry"
    (registry_root / "tables").mkdir(parents=True)
    (registry_root / "metrics").mkdir()
    (registry_root / "joins").mkdir()
    (registry_root / "examples").mkdir()

    (registry_root / "tables" / "dwd_app_event_di.yaml").write_text(
        """
table: dwd_app_event_di
partition:
  field: dt
fields:
  user_id:
    meaning: app user id
warnings:
  - dau counts logged-in users only
""".strip(),
        encoding="utf-8",
    )
    (registry_root / "metrics" / "dau.yaml").write_text(
        """
metric: dau
expression: COUNT(DISTINCT user_id)
source_table: dwd_app_event_di
""".strip(),
        encoding="utf-8",
    )

    run = run_daily_metric_mvp(
        runs_root=tmp_path / "runs",
        registry_root=registry_root,
        request="Build daily DAU from dwd_app_event_di into ads_app_dau_di for bizdate ${bizdate}",
        source_table="dwd_app_event_di",
        target_table="ads_app_dau_di",
        metric="dau",
        upstream_task_map={"dwd_app_event_di": "dwd_app_event_di_daily"},
    )

    assert (run.path / "intent.yaml").exists()
    assert (run.path / "context_pack.yaml").exists()
    assert (run.path / "etl_plan.md").exists()
    assert (run.path / "sql" / "03_insert_target_partition.sql").exists()
    assert (run.path / "validation" / "static_validation.json").exists()
    assert (run.path / "validation" / "zeppelin_probe_output.json").exists()
    assert (run.path / "scheduler" / "dolphinscheduler_task.yaml").exists()
    assert (run.path / "semantic_patch" / "table_ads_app_dau_di.yaml").exists()
    assert (run.path / "final" / "README.md").exists()

    scheduler = yaml.safe_load((run.path / "scheduler" / "dolphinscheduler_task.yaml").read_text(encoding="utf-8"))
    assert scheduler["publish"] is False
    assert scheduler["upstream_dependencies"] == ["dwd_app_event_di_daily"]

    validation = yaml.safe_load((run.path / "validation" / "static_validation.json").read_text(encoding="utf-8"))
    assert validation["passed"] is True
