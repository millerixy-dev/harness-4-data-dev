from pathlib import Path

from tools.run_artifacts import create_run, write_final_summary


def test_create_run_initializes_required_artifact_structure(tmp_path: Path):
    run = create_run(tmp_path, slug="app-dau", request="build daily app dau")

    assert run.run_id.endswith("_app-dau")
    assert (run.path / "request.md").read_text(encoding="utf-8") == "# Request\n\nbuild daily app dau\n"
    assert (run.path / "sql").is_dir()
    assert (run.path / "validation").is_dir()
    assert (run.path / "scheduler").is_dir()
    assert (run.path / "semantic_patch").is_dir()
    assert (run.path / "final").is_dir()


def test_write_final_summary_creates_review_artifact(tmp_path: Path):
    run = create_run(tmp_path, slug="app-dau", request="build daily app dau")

    path = write_final_summary(run.path, sql_files=["sql/03_insert_target_partition.sql"], warnings=["metric needs review"])

    content = path.read_text(encoding="utf-8")
    assert path == run.path / "final" / "README.md"
    assert "sql/03_insert_target_partition.sql" in content
    assert "metric needs review" in content
    assert "engineer review" in content
