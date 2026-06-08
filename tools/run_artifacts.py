from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class Run:
    run_id: str
    path: Path


def create_run(root: Path | str, slug: str, request: str) -> Run:
    run_id = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{slug}"
    path = Path(root) / run_id
    for directory in ["sql", "validation", "scheduler", "semantic_patch", "final"]:
        (path / directory).mkdir(parents=True, exist_ok=True)
    (path / "request.md").write_text(f"# Request\n\n{request}\n", encoding="utf-8")
    return Run(run_id=run_id, path=path)


def write_final_summary(run_path: Path | str, sql_files: list[str], warnings: list[str]) -> Path:
    path = Path(run_path) / "final" / "README.md"
    sql_lines = "\n".join(f"- {sql_file}" for sql_file in sql_files)
    warning_lines = "\n".join(f"- {warning}" for warning in warnings)
    path.write_text(
        "# Final Delivery\n\n"
        "This package is ready for engineer review.\n\n"
        "## SQL Files\n\n"
        f"{sql_lines}\n\n"
        "## Warnings\n\n"
        f"{warning_lines}\n",
        encoding="utf-8",
    )
    return path
