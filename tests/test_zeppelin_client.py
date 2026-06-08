from pathlib import Path

from integrations.zeppelin_client import RepairTracker, ZeppelinClient


def test_stub_zeppelin_client_persists_success_output(tmp_path: Path):
    client = ZeppelinClient(mode="stub")

    result = client.execute_sql(
        sql="SELECT 1",
        run_id="20260608_001_app_dau",
        output_path=tmp_path / "validation" / "zeppelin_probe_output.json",
    )

    assert result["status"] == "success"
    assert result["run_id"] == "20260608_001_app_dau"
    assert result["paragraph_ref"].startswith("stub://")
    assert (tmp_path / "validation" / "zeppelin_probe_output.json").exists()


def test_stub_zeppelin_client_persists_error_output(tmp_path: Path):
    client = ZeppelinClient(mode="stub")

    result = client.execute_sql(
        sql="SELECT FAIL_FROM_STUB",
        run_id="run_1",
        output_path=tmp_path / "validation" / "zeppelin_error.json",
    )

    assert result["status"] == "error"
    assert "FAIL_FROM_STUB" in result["error"]


def test_repair_tracker_stops_after_limit():
    tracker = RepairTracker(max_attempts=2)

    assert tracker.record_failure("probe") is True
    assert tracker.record_failure("probe") is True
    assert tracker.record_failure("probe") is False
    assert tracker.attempts["probe"] == 3
