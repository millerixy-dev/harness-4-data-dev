from pathlib import Path


def test_uv_project_runtime_is_declared():
    pyproject = Path("pyproject.toml").read_text(encoding="utf-8")
    python_version = Path(".python-version").read_text(encoding="utf-8").strip()

    assert "[project]" in pyproject
    assert "requires-python" in pyproject
    assert "pyyaml" in pyproject
    assert "pytest" in pyproject
    assert python_version


def test_dotenv_is_ignored_by_git():
    gitignore = Path(".gitignore").read_text(encoding="utf-8")

    assert ".env" in gitignore


def test_docs_use_uv_commands_not_host_python():
    docs = "\n".join(
        path.read_text(encoding="utf-8")
        for path in [Path("README.md"), Path("CLAUDE.md"), Path("guide.md")]
    )

    assert "uv run pytest" in docs
    assert "python3 -m pytest" not in docs
    assert "python3 -m pip install" not in docs
