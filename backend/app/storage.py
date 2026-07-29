from __future__ import annotations

import csv
import json
from pathlib import Path

from app.models import AuditDetail, AuditRow, AuditSummary
from app.reporting import build_markdown_report


ARTIFACTS = {
    "results": "audit_results.csv",
    "metrics": "audit_metrics.json",
    "report": "audit_report.md",
}


class AuditStorage:
    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def task_dir(self, audit_id: str) -> Path:
        if not audit_id or any(char not in "0123456789abcdef-" for char in audit_id.lower()):
            raise ValueError("Invalid audit id")
        return self.root / audit_id

    def save(self, detail: AuditDetail) -> None:
        task_dir = self.task_dir(detail.audit_id)
        task_dir.mkdir(parents=True, exist_ok=True)
        payload = detail.model_dump(mode="json")
        (task_dir / "audit_detail.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (task_dir / ARTIFACTS["metrics"]).write_text(
            json.dumps(detail.metrics.model_dump(mode="json"), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (task_dir / ARTIFACTS["report"]).write_text(
            build_markdown_report(detail), encoding="utf-8"
        )
        fields = list(AuditRow.model_fields) if detail.rows else []
        with (task_dir / ARTIFACTS["results"]).open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            if fields:
                writer.writeheader()
                writer.writerows(row.model_dump(mode="json") for row in detail.rows)

    def get(self, audit_id: str) -> AuditDetail | None:
        path = self.task_dir(audit_id) / "audit_detail.json"
        if not path.is_file():
            return None
        return AuditDetail.model_validate_json(path.read_text(encoding="utf-8"))

    def list(self, limit: int = 20) -> list[AuditSummary]:
        details: list[AuditDetail] = []
        for path in self.root.glob("*/audit_detail.json"):
            try:
                details.append(AuditDetail.model_validate_json(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
        details.sort(key=lambda item: item.created_at, reverse=True)
        return [
            AuditSummary(
                audit_id=item.audit_id,
                source_name=item.source_name,
                source_type=item.source_type,
                detector_mode=item.detector_mode,
                is_demo=item.is_demo,
                created_at=item.created_at,
                metrics=item.metrics,
            )
            for item in details[:limit]
        ]

    def artifact_path(self, audit_id: str, artifact: str) -> Path | None:
        filename = ARTIFACTS.get(artifact)
        if filename is None:
            return None
        path = self.task_dir(audit_id) / filename
        return path if path.is_file() else None
