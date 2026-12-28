"""Bước 8: Audit Log & AI Attribution — lưu vết chạy an toàn, không ghi text gốc/raw_text (S3)."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from safe_ai_pipeline.redact import classify_and_redact

# Các khóa nhạy cảm tuyệt đối không được ghi vào audit log
_FORBIDDEN_KEYS = frozenset(
    {
        "raw_text",
        "original_text",
        "text",
        "prompt_text",
        "sanitized_text",
        "secret",
        "password",
        "token",
        "api_key",
    }
)


def _strip_sensitive_fields(obj: Any) -> Any:
    """Loại bỏ đệ quy các trường chứa text gốc hoặc raw_text của model trước khi ghi log."""
    if isinstance(obj, dict):
        return {
            k: _strip_sensitive_fields(v)
            for k, v in obj.items()
            if k.lower() not in _FORBIDDEN_KEYS
        }
    if isinstance(obj, list):
        return [_strip_sensitive_fields(item) for item in obj]
    return obj


def _update_summary(log_path: Path, summary_path: Path) -> None:
    """Tổng hợp nhanh thống kê từ audit_log.jsonl vào audit_summary.json."""
    total = 0
    by_redaction: dict[str, int] = {}
    by_qa_decision: dict[str, int] = {}
    by_task: dict[str, int] = {}

    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        total += 1

        task = rec.get("task", "unknown")
        by_task[task] = by_task.get(task, 0) + 1

        red_status = (rec.get("redaction") or {}).get("status", "UNKNOWN")
        by_redaction[red_status] = by_redaction.get(red_status, 0) + 1

        qa_dec = (rec.get("qa") or {}).get("decision")
        if qa_dec:
            by_qa_decision[qa_dec] = by_qa_decision.get(qa_dec, 0) + 1

    summary = {
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_runs": total,
        "by_task": by_task,
        "by_redaction_status": by_redaction,
        "by_qa_decision": by_qa_decision,
    }
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")


def record_audit(event: dict, reports_dir: str = "reports") -> str:
    """Ghi 1 bản ghi audit (JSONL) và cập nhật audit_summary.json; trả về đường dẫn file log."""
    out_dir = Path(reports_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    clean_event = _strip_sensitive_fields(dict(event))
    clean_event.setdefault("timestamp_utc", datetime.now(timezone.utc).isoformat())

    log_path = out_dir / "audit_log.jsonl"
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(clean_event, ensure_ascii=False) + "\n")

    _update_summary(log_path, out_dir / "audit_summary.json")
    return str(log_path)


def generate_redaction_report(
    samples_path: str = "samples/s4_redaction_samples.json",
    reports_dir: str = "reports",
) -> str:
    """Chạy classify_and_redact trên bộ 10 mẫu mock S4 và tự xuất reports/redaction_report.json."""
    samples = json.loads(Path(samples_path).read_text(encoding="utf-8"))
    results = []
    passed = 0

    for item in samples:
        res = classify_and_redact(item["input"])
        matched = res.status == item["expected_status"]
        if matched:
            passed += 1
        results.append(
            {
                "id": item["id"],
                "description": item["description"],
                "expected_status": item["expected_status"],
                "actual_status": res.status,
                "passed": matched,
                "pipeline_stopped": res.status == "BLOCKED",
                "findings": res.findings,
                "blocked_reasons": res.blocked_reasons,
            }
        )

    out_dir = Path(reports_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = out_dir / "redaction_report.json"
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_samples": len(samples),
        "passed": passed,
        "results": results,
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(report_path)


__all__ = ["record_audit", "generate_redaction_report"]
