import argparse
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import yaml


@dataclass(frozen=True)
class HiveConnectionConfig:
    host: str
    port: int = 10000
    username: str = ""
    password: str = ""
    auth: str = "NONE"


def _load_dotenv(path: Path = Path(".env")) -> dict[str, str]:
    if not path.exists():
        return {}
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def _env_value(name: str, dotenv: dict[str, str], default: str = "") -> str:
    return os.environ.get(name) or dotenv.get(name, default)


def load_config_from_env() -> HiveConnectionConfig:
    dotenv = _load_dotenv()
    host = _env_value("HIVE_HOST", dotenv)
    if not host:
        raise ValueError("HIVE_HOST environment variable is required")
    return HiveConnectionConfig(
        host=host,
        port=int(_env_value("HIVE_PORT", dotenv, "10000")),
        username=_env_value("HIVE_USER", dotenv),
        password=_env_value("HIVE_PASSWORD", dotenv),
        auth=_env_value("HIVE_AUTH", dotenv, "NONE"),
    )


LAYER_PREFIXES = {
    "ods_": "ods",
    "dwd_": "dwd",
    "dws_": "dws",
    "ads_": "ads",
    "dim_": "dim",
}


def _infer_layer(table_name: str) -> str:
    for prefix, layer in LAYER_PREFIXES.items():
        if table_name.startswith(prefix):
            return layer
    return "unknown"


def build_table_card(metadata: dict[str, Any]) -> dict[str, Any]:
    database = metadata.get("database", "")
    table_name = metadata["table"]
    table_comment = metadata.get("comment", "")
    partition_keys = metadata.get("partition_keys", [])
    columns = metadata.get("columns", [])

    partition_field = partition_keys[0]["name"] if partition_keys else ""
    partition_format = "yyyyMMdd" if partition_field == "dt" else "TODO"

    fields: dict[str, Any] = {}
    for col in columns:
        fields[col["name"]] = {
            "type": col.get("type", "unknown"),
            "meaning": col.get("comment") or "TODO: confirm business meaning",
            "comment": col.get("comment", ""),
            "nullable": col.get("nullable"),
        }
    for part in partition_keys:
        fields[part["name"]] = {
            "type": part.get("type", "unknown"),
            "meaning": part.get("comment") or "TODO: confirm business meaning",
            "comment": part.get("comment", ""),
            "nullable": part.get("nullable"),
        }

    common_filters = [f"{partition_field} = '${{bizdate}}'"] if partition_field else []
    warnings = ["Do not invent business meanings; confirm TODO fields before relying on this table card"]
    if any(f["meaning"].startswith("TODO") for f in fields.values()):
        warnings.append("Some fields lack Hive comments and need business meaning confirmation")

    partition_fields = [
        {
            "name": p["name"],
            "type": p.get("type", "unknown"),
            "comment": p.get("comment", ""),
            "format": "yyyyMMdd" if p["name"] == "dt" else "TODO",
        }
        for p in partition_keys
    ]

    fqn = f"{database}.{table_name}" if database else table_name

    recommended_checks = []
    if not partition_field:
        warnings.append("No partition field detected; queries may scan the full table")
        recommended_checks.append(f"{fqn} appears unpartitioned; confirm expected table size before full scan")

    sample_sql = f"SELECT *\nFROM {fqn}\nLIMIT 20" if database else f"SELECT *\nFROM {table_name}\nLIMIT 20"

    return {
        "database": database,
        "table": table_name,
        "fully_qualified_name": fqn,
        "layer": _infer_layer(table_name),
        "storage": "hive",
        "grain": table_comment or "TODO: confirm table grain with data owner",
        "partition": {
            "fields": partition_fields,
            "primary_field": partition_field or None,
            "format": partition_format if partition_field else None,
        },
        "fields": fields,
        "common_filters": common_filters,
        "sample": {
            "enabled": False,
            "row_limit": 20,
            "sample_sql": sample_sql,
        },
        "quality": {
            "primary_key_candidates": [],
            "recommended_checks": recommended_checks,
        },
        "warnings": warnings,
    }


def write_table_card(card: dict[str, Any], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(yaml.safe_dump(card, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return output_path


def parse_describe_formatted_rows(database: str, table: str, rows: list[tuple[str, str, str]]) -> dict[str, Any]:
    comment = ""
    columns = []
    partition_keys = []
    in_partitions = False
    in_details = False

    for col_name, data_type, col_comment in rows:
        if col_name == "" and data_type == "" and col_comment == "":
            continue
        if col_name == "# Partition Information":
            in_partitions = True
            in_details = False
            continue
        if col_name == "# Detailed Table Information":
            in_details = True
            in_partitions = False
            continue
        if col_name == "# col_name" and data_type == "data_type":
            continue

        if in_details:
            if col_name == "Comment:":
                comment = data_type
            continue

        if in_partitions and col_name and not col_name.startswith("#"):
            partition_keys.append({
                "name": col_name,
                "type": data_type,
                "comment": col_comment or "",
            })
        elif not in_partitions and not in_details and col_name and not col_name.startswith("#"):
            columns.append({
                "name": col_name,
                "type": data_type,
                "comment": col_comment or "",
            })

    return {
        "database": database,
        "table": table,
        "comment": comment,
        "columns": columns,
        "partition_keys": partition_keys,
    }


def fetch_metadata_from_hive(
    config: HiveConnectionConfig,
    database: str,
    table: str,
    connection_factory: Callable | None = None,
) -> dict[str, Any]:
    if connection_factory is None:
        from pyhive import hive

        connection_factory = hive.connect

    connection = connection_factory(
        host=config.host,
        port=config.port,
        username=config.username,
        password=config.password,
        auth=config.auth,
        database=database,
    )
    try:
        cursor = connection.cursor()
        cursor.execute(f"DESCRIBE FORMATTED `{database}`.`{table}`")
        return parse_describe_formatted_rows(database, table, cursor.fetchall())
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Generate Hive table card from Hive DESCRIBE FORMATTED metadata")
    parser.add_argument("--database", required=True)
    parser.add_argument("--table", required=True)
    parser.add_argument("--metadata-fixture", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.metadata_fixture:
        metadata = json.loads(args.metadata_fixture.read_text(encoding="utf-8"))
    else:
        config = load_config_from_env()
        metadata = fetch_metadata_from_hive(config, args.database, args.table)

    card = build_table_card(metadata)
    output_path = args.output or Path("semantic-registry/tables") / f"{args.table}.yaml"
    write_table_card(card, output_path)


if __name__ == "__main__":
    main()