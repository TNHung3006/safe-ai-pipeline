"""Unit tests cho Bước 2: safe_ai_pipeline.redact (đủ 10 mẫu mock S4)."""

import json
from pathlib import Path

from safe_ai_pipeline.redact import RedactionResult, classify_and_redact

SAMPLES_FILE = Path(__file__).resolve().parents[1] / "samples" / "s4_redaction_samples.json"


def test_ten_s4_redaction_samples():
    samples = json.loads(SAMPLES_FILE.read_text(encoding="utf-8"))
    assert len(samples) == 10

    for item in samples:
        res = classify_and_redact(item["input"])
        assert isinstance(res, RedactionResult)
        assert res.status == item["expected_status"], (
            f"{item['id']} expected {item['expected_status']}, got {res.status}"
        )
        if res.status == "BLOCKED":
            assert res.sanitized_text == ""
            assert len(res.blocked_reasons) > 0
        elif res.status == "REDACTED":
            assert len(res.findings) > 0
            assert res.sanitized_text != item["input"]
        else:
            assert res.findings == []
            assert res.sanitized_text == item["input"]


def test_redacted_placeholders_strip_sensitive_values():
    raw = "User dev.mock@example.com (0900123456) uses FAKE_API_KEY_DEMO_99 at 10.0.1.15"
    res = classify_and_redact(raw)
    assert res.status == "REDACTED"
    assert "dev.mock@example.com" not in res.sanitized_text
    assert "0900123456" not in res.sanitized_text
    assert "FAKE_API_KEY_DEMO_99" not in res.sanitized_text
    assert "10.0.1.15" not in res.sanitized_text
    assert "[EMAIL_REDACTED]" in res.sanitized_text
    assert "[PHONE_REDACTED]" in res.sanitized_text
    assert "[API_KEY_REDACTED]" in res.sanitized_text
    assert "[INTERNAL_IP_REDACTED]" in res.sanitized_text


def test_blocked_stops_pipeline_without_leaking_text():
    raw = "Connect using postgres://mock_user:mock_pw@db.internal:5432/app"
    res = classify_and_redact(raw)
    assert res.status == "BLOCKED"
    assert res.sanitized_text == ""
    assert any("database connection" in r.lower() for r in res.blocked_reasons)
