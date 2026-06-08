import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class ZeppelinClient:
    def __init__(self, mode: str = "stub"):
        if mode != "stub":
            raise ValueError("Only stub mode is implemented in the MVP")
        self.mode = mode

    def execute_sql(self, sql: str, run_id: str, output_path: Path | str) -> dict[str, Any]:
        status = "error" if "FAIL_FROM_STUB" in sql else "success"
        result = {
            "status": status,
            "run_id": run_id,
            "paragraph_ref": f"stub://zeppelin/{run_id}",
            "row_count": 0 if status == "success" else None,
            "sample_rows": [] if status == "success" else None,
            "error": f"Stub execution failed for SQL containing FAIL_FROM_STUB: {sql}" if status == "error" else None,
        }
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return result


@dataclass
class RepairTracker:
    max_attempts: int
    attempts: dict[str, int] = field(default_factory=dict)

    def record_failure(self, stage: str) -> bool:
        self.attempts[stage] = self.attempts.get(stage, 0) + 1
        return self.attempts[stage] <= self.max_attempts
