from pathlib import Path

from tools.registry_loader import SemanticRegistry


def test_loads_table_card_fields_and_warnings(tmp_path: Path):
    registry_root = tmp_path / "semantic-registry"
    tables_dir = registry_root / "tables"
    tables_dir.mkdir(parents=True)
    (tables_dir / "ods_app_event_log.yaml").write_text(
        """
table: ods_app_event_log
layer: ods
storage: hive
grain: one row per app event
partition:
  field: dt
  format: yyyyMMdd
fields:
  user_id:
    meaning: app user id
    nullable: true
  event_name:
    meaning: app event name
warnings:
  - dt is ingestion date, not event date
""".strip(),
        encoding="utf-8",
    )

    registry = SemanticRegistry(registry_root)

    table = registry.get_table("ods_app_event_log")
    assert table["grain"] == "one row per app event"
    assert table["partition"]["field"] == "dt"
    assert table["fields"]["user_id"]["meaning"] == "app user id"
    assert table["warnings"] == ["dt is ingestion date, not event date"]


def test_loads_metrics_joins_and_examples(tmp_path: Path):
    registry_root = tmp_path / "semantic-registry"
    for dirname in ["metrics", "joins", "examples"]:
        (registry_root / dirname).mkdir(parents=True)

    (registry_root / "metrics" / "dau.yaml").write_text(
        """
metric: dau
expression: COUNT(DISTINCT user_id)
""".strip(),
        encoding="utf-8",
    )
    (registry_root / "joins" / "user_device.yaml").write_text(
        """
join: user_device
left_table: dwd_app_event_di
right_table: dim_user_device_df
keys:
  - user_id
""".strip(),
        encoding="utf-8",
    )
    (registry_root / "examples" / "daily_dau.yaml").write_text(
        """
question: daily active users
sql: SELECT dt, COUNT(DISTINCT user_id) AS dau FROM dwd_app_event_di GROUP BY dt
""".strip(),
        encoding="utf-8",
    )

    registry = SemanticRegistry(registry_root)

    assert registry.get_metric("dau")["expression"] == "COUNT(DISTINCT user_id)"
    assert registry.get_join("user_device")["keys"] == ["user_id"]
    assert registry.list_examples()[0]["question"] == "daily active users"


def test_missing_entries_return_none(tmp_path: Path):
    registry = SemanticRegistry(tmp_path / "semantic-registry")

    assert registry.get_table("missing_table") is None
    assert registry.get_metric("missing_metric") is None
    assert registry.get_join("missing_join") is None
