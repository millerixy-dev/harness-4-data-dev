from tools.etl_workflow import generate_etl_plan, infer_intent, render_sql_artifacts


def test_infer_intent_extracts_hive_etl_task_shape():
    intent = infer_intent(
        "Build daily DAU from dwd_app_event_di into ads_app_dau_di for bizdate ${bizdate}",
        known_tables=["dwd_app_event_di"],
        known_metrics=["dau"],
    )

    assert intent["task_type"] == "hive_etl"
    assert intent["source_tables"] == ["dwd_app_event_di"]
    assert intent["target_table"] == "ads_app_dau_di"
    assert intent["metrics"] == ["dau"]
    assert intent["time_semantics"]["bizdate"] == "${bizdate}"


def test_generate_etl_plan_uses_context_pack():
    plan = generate_etl_plan(
        intent={"source_tables": ["dwd_app_event_di"], "target_table": "ads_app_dau_di", "metrics": ["dau"]},
        context_pack={
            "tables": [{"table": "dwd_app_event_di", "partition": {"field": "dt"}}],
            "metrics": [{"metric": "dau", "expression": "COUNT(DISTINCT user_id)"}],
            "warnings": ["dau counts logged-in users only"],
        },
    )

    assert "dwd_app_event_di" in plan
    assert "ads_app_dau_di" in plan
    assert "COUNT(DISTINCT user_id)" in plan
    assert "dau counts logged-in users only" in plan


def test_render_sql_artifacts_for_daily_metric():
    sql = render_sql_artifacts(
        source_table="dwd_app_event_di",
        target_table="ads_app_dau_di",
        metric_name="dau",
        metric_expression="COUNT(DISTINCT user_id)",
        partition_field="dt",
    )

    assert set(sql) == {
        "01_probe_source.sql",
        "02_create_target_table.sql",
        "03_insert_target_partition.sql",
        "04_validate_result.sql",
        "05_reconcile.sql",
    }
    assert "WHERE dt = '${bizdate}'" in sql["01_probe_source.sql"]
    assert "INSERT OVERWRITE TABLE ads_app_dau_di PARTITION (dt = '${bizdate}')" in sql["03_insert_target_partition.sql"]
    assert "COUNT(DISTINCT user_id) AS dau" in sql["03_insert_target_partition.sql"]
