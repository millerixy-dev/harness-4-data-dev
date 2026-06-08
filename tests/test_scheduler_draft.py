from pathlib import Path

import yaml

from tools.scheduler_draft import write_dolphinscheduler_draft


def test_writes_dolphinscheduler_task_draft(tmp_path: Path):
    path = write_dolphinscheduler_draft(
        output_dir=tmp_path / "scheduler",
        task_name="ads_app_dau_di",
        sql_entrypoint="final/final_insert.sql",
        source_tables=["dwd_app_event_di"],
        upstream_task_map={"dwd_app_event_di": "dwd_app_event_di_daily"},
        owner="data-engineer",
    )

    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert path.name == "dolphinscheduler_task.yaml"
    assert payload["task_name"] == "ads_app_dau_di"
    assert payload["bizdate_param"] == "${bizdate}"
    assert payload["sql_entrypoint"] == "final/final_insert.sql"
    assert payload["upstream_dependencies"] == ["dwd_app_event_di_daily"]
    assert payload["owner"] == "data-engineer"
    assert payload["publish"] is False


def test_missing_upstream_dependency_is_recorded_as_suggestion_warning(tmp_path: Path):
    path = write_dolphinscheduler_draft(
        output_dir=tmp_path / "scheduler",
        task_name="ads_app_dau_di",
        sql_entrypoint="final/final_insert.sql",
        source_tables=["unknown_source"],
        upstream_task_map={},
        owner="TODO",
    )

    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert payload["upstream_dependencies"] == []
    assert payload["warnings"] == ["No upstream task mapping found for source table: unknown_source"]
    assert payload["publish"] is False
