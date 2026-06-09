import json
import subprocess
from pathlib import Path

import pytest
import yaml

from tools.hive_metastore_table_card import (
    HiveConnectionConfig,
    build_table_card,
    fetch_metadata_from_hive,
    load_config_from_env,
    parse_describe_formatted_rows,
)


def sample_metadata():
    return {
        "database": "app",
        "table": "dwd_app_event_di",
        "comment": "one row per cleaned app event",
        "columns": [
            {"name": "user_id", "type": "string", "comment": "app user id after cleaning"},
            {"name": "event_name", "type": "string", "comment": ""},
            {"name": "event_time", "type": "timestamp", "comment": "client-side event timestamp"},
        ],
        "partition_keys": [
            {"name": "dt", "type": "string", "comment": "business partition date"},
        ],
    }


def describe_formatted_rows():
    return [
        ("# col_name", "data_type", "comment"),
        ("user_id", "string", "app user id after cleaning"),
        ("event_name", "string", ""),
        ("event_time", "timestamp", "client-side event timestamp"),
        ("", "", ""),
        ("# Partition Information", "", ""),
        ("# col_name", "data_type", "comment"),
        ("dt", "string", "business partition date"),
        ("", "", ""),
        ("# Detailed Table Information", "", ""),
        ("Database:", "app", ""),
        ("Table:", "dwd_app_event_di", ""),
        ("Comment:", "one row per cleaned app event", ""),
    ]


def test_load_config_from_env_requires_hive_host(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("HIVE_HOST", raising=False)

    with pytest.raises(ValueError, match="HIVE_HOST"):
        load_config_from_env()


def test_load_config_from_dotenv_file_when_shell_env_missing(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name in ["HIVE_HOST", "HIVE_PORT", "HIVE_USER", "HIVE_PASSWORD", "HIVE_AUTH"]:
        monkeypatch.delenv(name, raising=False)
    (tmp_path / ".env").write_text(
        "\n".join(
            [
                "HIVE_HOST=hive-server.example.com",
                "HIVE_PORT=10000",
                "HIVE_USER=data_dev",
                "HIVE_PASSWORD=secret",
                "HIVE_AUTH=LDAP",
            ]
        ),
        encoding="utf-8",
    )

    config = load_config_from_env()

    assert config == HiveConnectionConfig(
        host="hive-server.example.com",
        port=10000,
        username="data_dev",
        password="secret",
        auth="LDAP",
    )


def test_shell_environment_overrides_dotenv(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "\n".join(
            [
                "HIVE_HOST=dotenv-host",
                "HIVE_PORT=10000",
                "HIVE_USER=dotenv-user",
                "HIVE_PASSWORD=dotenv-password",
                "HIVE_AUTH=NONE",
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("HIVE_HOST", "shell-host")
    monkeypatch.setenv("HIVE_PORT", "10001")
    monkeypatch.setenv("HIVE_USER", "shell-user")
    monkeypatch.setenv("HIVE_PASSWORD", "shell-password")
    monkeypatch.setenv("HIVE_AUTH", "CUSTOM")

    config = load_config_from_env()

    assert config == HiveConnectionConfig(
        host="shell-host",
        port=10001,
        username="shell-user",
        password="shell-password",
        auth="CUSTOM",
    )


def test_parse_describe_formatted_rows_extracts_columns_partitions_and_comment():
    metadata = parse_describe_formatted_rows("app", "dwd_app_event_di", describe_formatted_rows())

    assert metadata == sample_metadata()


def test_fetch_metadata_from_hive_uses_pyhive_connection_factory():
    class Cursor:
        def __init__(self):
            self.sql = None

        def execute(self, sql):
            self.sql = sql

        def fetchall(self):
            return describe_formatted_rows()

        def close(self):
            pass

    class Connection:
        def __init__(self):
            self.cursor_obj = Cursor()
            self.closed = False

        def cursor(self):
            return self.cursor_obj

        def close(self):
            self.closed = True

    created = {}

    def connection_factory(**kwargs):
        created["kwargs"] = kwargs
        created["connection"] = Connection()
        return created["connection"]

    metadata = fetch_metadata_from_hive(
        HiveConnectionConfig(
            host="hive-server.example.com",
            port=10000,
            username="data_dev",
            password="secret",
            auth="LDAP",
        ),
        database="app",
        table="dwd_app_event_di",
        connection_factory=connection_factory,
    )

    assert metadata == sample_metadata()
    assert created["kwargs"] == {
        "host": "hive-server.example.com",
        "port": 10000,
        "username": "data_dev",
        "password": "secret",
        "auth": "LDAP",
        "database": "app",
    }
    assert created["connection"].cursor_obj.sql == "DESCRIBE FORMATTED `app`.`dwd_app_event_di`"
    assert created["connection"].closed is True


def test_build_table_card_maps_hive_metadata_to_rich_yaml_shape():
    card = build_table_card(sample_metadata())

    assert card["database"] == "app"
    assert card["table"] == "dwd_app_event_di"
    assert card["fully_qualified_name"] == "app.dwd_app_event_di"
    assert card["layer"] == "dwd"
    assert card["storage"] == "hive"
    assert card["grain"] == "one row per cleaned app event"
    assert card["partition"] == {
        "fields": [{"name": "dt", "type": "string", "comment": "business partition date", "format": "yyyyMMdd"}],
        "primary_field": "dt",
        "format": "yyyyMMdd",
    }
    assert card["fields"]["user_id"] == {
        "type": "string",
        "meaning": "app user id after cleaning",
        "comment": "app user id after cleaning",
        "nullable": None,
    }
    assert card["fields"]["event_name"] == {
        "type": "string",
        "meaning": "TODO: confirm business meaning",
        "comment": "",
        "nullable": None,
    }
    assert card["fields"]["dt"]["type"] == "string"
    assert card["fields"]["dt"]["comment"] == "business partition date"
    assert card["common_filters"] == ["dt = '${bizdate}'"]
    assert card["sample"]["enabled"] is False
    assert "FROM app.dwd_app_event_di" in card["sample"]["sample_sql"]
    assert card["quality"]["primary_key_candidates"] == []
    assert "Do not invent business meanings" in card["warnings"][0]


def test_build_table_card_adds_unpartitioned_warning_and_quality_hint():
    metadata = sample_metadata()
    metadata["partition_keys"] = []

    card = build_table_card(metadata)

    assert card["partition"] == {"fields": [], "primary_field": None, "format": None}
    assert card["common_filters"] == []
    assert "No partition field detected; queries may scan the full table" in card["warnings"]
    assert "confirm expected table size before full scan" in card["quality"]["recommended_checks"][0]


def test_cli_generates_table_card_from_metadata_fixture(tmp_path: Path):
    fixture = tmp_path / "metadata.json"
    output = tmp_path / "semantic-registry" / "tables" / "dwd_app_event_di.yaml"
    fixture.write_text(json.dumps(sample_metadata()), encoding="utf-8")

    subprocess.run(
        [
            "uv",
            "run",
            "python",
            "-m",
            "tools.hive_metastore_table_card",
            "--database",
            "app",
            "--table",
            "dwd_app_event_di",
            "--metadata-fixture",
            str(fixture),
            "--output",
            str(output),
        ],
        check=True,
    )

    payload = yaml.safe_load(output.read_text(encoding="utf-8"))
    assert payload["table"] == "dwd_app_event_di"
    assert payload["fully_qualified_name"] == "app.dwd_app_event_di"
    assert payload["partition"]["primary_field"] == "dt"
    assert payload["fields"]["dt"]["type"] == "string"
    assert payload["fields"]["dt"]["comment"] == "business partition date"
    assert payload["fields"]["user_id"]["type"] == "string"
    assert payload["sample"]["enabled"] is False
