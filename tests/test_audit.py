"""Unit tests cho Bước 8: safe_ai_pipeline.audit (lưu vết & không rò text gốc/raw_text)."""

import json
from pathlib import Path

from safe_ai_pipeline.audit import generate_redaction_report, record_audit

SAMPLES_FILE = Path(__file__).resolve().parents[1] / "samples" / "s4_redaction_samples.json"


def test_record_audit_writes_jsonl_and_strips_sensitive_text(tmp_path):
    event = {
        "request_id": "req-001",
        "task": "generate",
        "original_text": "SECRET_INPUT_MUST_NOT_BE_LOGGED",
        "guard": {"ok": True, "token_count": 42, "max_tokens": 2000, "reason": None},
        "redaction": {"status": "REDACTED", "findings": [{"kind": "email", "placeholder": "[EMAIL_REDACTED]", "count": 1}], "blocked_reasons": []},
        "prompt": {"template_id": "generate_discount", "version": "v1.0"},
        "models": [
            {"model": "groq:qwen/qwen3.8-27b", "latency_ms": 1200, "error": None, "raw_text": "RAW_MODEL_OUTPUT_MUST_NOT_BE_LOGGED"}
        ],
        "validation": {"ok": True, "errors": [], "attempts": 1},
        "qa": {"decision": "ACCEPT", "passed": 7, "total": 7},
        "ai_attribution": {"tool": "LLM API (groq)", "purpose": "generate discount function", "human_edits": "reviewed and verified tests"},
    }

    log_path_str = record_audit(event, reports_dir=str(tmp_path))
    log_path = Path(log_path_str)
    summary_path = tmp_path / "audit_summary.json"

    assert log_path.exists()
    assert summary_path.exists()

    log_content = log_path.read_text(encoding="utf-8")
    assert "SECRET_INPUT_MUST_NOT_BE_LOGGED" not in log_content
    assert "RAW_MODEL_OUTPUT_MUST_NOT_BE_LOGGED" not in log_content

    record = json.loads(log_content.strip())
    assert record["request_id"] == "req-001"
    assert record["redaction"]["status"] == "REDACTED"
    assert record["qa"]["decision"] == "ACCEPT"
    assert "raw_text" not in record["models"][0]
    assert "original_text" not in record

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["total_runs"] == 1
    assert summary["by_redaction_status"]["REDACTED"] == 1
    assert summary["by_qa_decision"]["ACCEPT"] == 1


def test_generate_redaction_report_covers_all_10_samples(tmp_path):
    report_path = Path(generate_redaction_report(str(SAMPLES_FILE), reports_dir=str(tmp_path)))
    assert report_path.exists()

    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["total_samples"] == 10
    assert report["passed"] == 10
    blocked_items = [r for r in report["results"] if r["expected_status"] == "BLOCKED"]
    assert len(blocked_items) == 3
    assert all(r["pipeline_stopped"] is True for r in blocked_items)


def test_record_audit_redacts_secrets_in_values_and_handles_non_string_keys(tmp_path):
    log_path = Path(
        record_audit(
            {
                1: "non-string-key-value",
                "qa": {"failures": ["leak sk-abcdefgh12345678"]},
            },
            reports_dir=str(tmp_path),
        )
    )
    content = log_path.read_text(encoding="utf-8")
    assert "sk-abcdefgh12345678" not in content
    assert "[API_KEY_REDACTED]" in content
    rec = json.loads(content.strip())
    assert rec["1"] == "non-string-key-value"


def test_record_audit_preserves_redaction_blocked_reasons(tmp_path):
    log_path = Path(
        record_audit(
            {
                "request_id": "req-blocked",
                "redaction": {
                    "status": "BLOCKED",
                    "findings": [{"kind": "confidential_marker", "placeholder": "[BLOCKED]", "count": 1}],
                    "blocked_reasons": ["Detected confidential document marker"],
                },
            },
            reports_dir=str(tmp_path),
        )
    )
    rec = json.loads(log_path.read_text(encoding="utf-8").strip())
    assert rec["redaction"]["blocked_reasons"] == ["Detected confidential document marker"]
    assert rec["redaction"]["findings"][0]["kind"] == "confidential_marker"
