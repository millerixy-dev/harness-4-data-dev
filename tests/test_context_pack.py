from pathlib import Path

from tools.context_pack import build_context_pack


def test_builds_context_pack_with_registry_and_hive_metadata(tmp_path: Path):
    registry_root = tmp_path / "semantic-registry"
    (registry_root / "tables").mkdir(parents=True)
    (registry_root / "metrics").mkdir()
    (registry_root / "joins").mkdir()
    (registry_root / "examples").mkdir()

    (registry_root / "tables" / "dwd_app_event_di.yaml").write_text(
        """
table: dwd_app_event_di
grain: one row per cleaned app event
partition:
  field: dt
fields:
  user_id:
    meaning: app user id
warnings:
  - use COUNT(DISTINCT user_id)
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
    (registry_root / "joins" / "app_user_join.yaml").write_text(
        """
join: app_user_join
left_table: dwd_app_event_di
right_table: dim_user_df
keys:
  - user_id
""".strip(),
        encoding="utf-8",
    )

    pack = build_context_pack(
        registry_root,
        tables=["dwd_app_event_di", "missing_table"],
        metrics=["dau", "missing_metric"],
        joins=["app_user_join", "missing_join"],
        hive_metadata={
            "dwd_app_event_di": {
                "columns": {"user_id": "string", "dt": "string"},
                "location": "hdfs://warehouse/dwd_app_event_di",
            }
        },
    )

    assert pack["tables"][0]["table"] == "dwd_app_event_di"
    assert pack["tables"][0]["hive_metadata"]["columns"]["dt"] == "string"
    assert pack["metrics"][0]["metric"] == "dau"
    assert pack["joins"][0]["join"] == "app_user_join"
    assert "Missing table semantic entry: missing_table" in pack["warnings"]
    assert "Missing metric semantic entry: missing_metric" in pack["warnings"]
    assert "Missing join semantic entry: missing_join" in pack["warnings"]
