from pathlib import Path


def test_hive_metastore_table_card_skill_documents_env_and_yaml_contract():
    skill_path = Path("skills/hive-metastore-table-card.md")

    content = skill_path.read_text(encoding="utf-8")

    for env_name in [
        "HIVE_HOST",
        "HIVE_PORT",
        "HIVE_USER",
        "HIVE_PASSWORD",
        "HIVE_AUTH",
    ]:
        assert env_name in content

    for yaml_key in [
        "table:",
        "layer:",
        "storage: hive",
        "grain:",
        "partition:",
        "fields:",
        "common_filters:",
        "warnings:",
    ]:
        assert yaml_key in content

    assert "semantic-registry/tables/<table>.yaml" in content
    assert "uv run python -m tools.hive_metastore_table_card" in content
    assert "PyHive" in content
    assert "Do not invent business meanings" in content


def test_zeppelin_validation_skill_adapts_notebook_sparksql_workflow():
    content = Path("skills/zeppelin-validation.md").read_text(encoding="utf-8")

    for phrase in [
        "ZEPPELIN_HOST",
        "ZEPPELIN_USER",
        "ZEPPELIN_PASSWORD",
        "zeppelin_ops.sh",
        "run-paragraph",
        "run-existing-paragraph",
        "diagnose-rerun",
        "static safety validation",
        "REVIEW_REQUIRED=1",
        "INSERT OVERWRITE",
        "async",
        "poll",
        "NOTE_ID",
        "PARAGRAPH_ID",
        "RECOVERY_RETRY_COUNT",
        "Do not print credentials",
    ]:
        assert phrase in content
