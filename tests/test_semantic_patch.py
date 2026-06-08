from pathlib import Path

import yaml

from tools.semantic_patch import write_metric_patch, write_table_patch


def test_writes_reviewable_metric_patch(tmp_path: Path):
    output_dir = tmp_path / "semantic_patch"

    path = write_metric_patch(
        output_dir,
        name="retention_1d",
        expression="COUNT(DISTINCT retained_user_id) / COUNT(DISTINCT user_id)",
        source_table="dws_user_retention_1d",
        warnings=["confirm denominator with data owner"],
    )

    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert path.name == "metric_retention_1d.yaml"
    assert payload["review_required"] is True
    assert payload["metric"] == "retention_1d"
    assert payload["source_table"] == "dws_user_retention_1d"
    assert payload["warnings"] == ["confirm denominator with data owner"]


def test_writes_reviewable_table_patch(tmp_path: Path):
    output_dir = tmp_path / "semantic_patch"

    path = write_table_patch(
        output_dir,
        table="ads_app_dau_di",
        grain="one row per dt",
        partition_field="dt",
    )

    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert path.name == "table_ads_app_dau_di.yaml"
    assert payload["review_required"] is True
    assert payload["table"] == "ads_app_dau_di"
    assert payload["partition"]["field"] == "dt"
