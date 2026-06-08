from validation.sql_validator import validate_sql


def test_blocks_dangerous_operations():
    report = validate_sql("DROP TABLE ads_app_dau_di", large_tables={})

    assert report["passed"] is False
    assert report["errors"][0]["type"] == "dangerous_operation"


def test_blocks_missing_partition_filter_on_large_table():
    report = validate_sql(
        "SELECT user_id FROM dwd_app_event_di",
        large_tables={"dwd_app_event_di": "dt"},
    )

    assert report["passed"] is False
    assert report["errors"][0]["type"] == "missing_partition_filter"
    assert report["errors"][0]["table"] == "dwd_app_event_di"


def test_blocks_join_without_condition():
    report = validate_sql(
        "SELECT * FROM dwd_app_event_di JOIN dim_user_df",
        large_tables={},
    )

    assert report["passed"] is False
    assert report["errors"][0]["type"] == "join_without_condition"


def test_allows_valid_partitioned_query_and_warns_unknown_metric():
    report = validate_sql(
        "SELECT dt, COUNT(DISTINCT user_id) AS unknown_metric FROM dwd_app_event_di WHERE dt = '${bizdate}' GROUP BY dt",
        large_tables={"dwd_app_event_di": "dt"},
        known_metrics={"dau"},
    )

    assert report["passed"] is True
    assert report["errors"] == []
    assert report["warnings"][0]["type"] == "unknown_metric"
    assert report["warnings"][0]["metric"] == "unknown_metric"
