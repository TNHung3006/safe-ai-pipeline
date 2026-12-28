"""Unit tests cho Bước 2: safe_ai_pipeline.redact (đủ 10 mẫu mock S4)."""

import json
from pathlib import Path

from safe_ai_pipeline.redact import RedactionResult, classify_and_redact

SAMPLES_FILE = Path(__file__).resolve().parents[1] / "samples" / "s4_samples.json"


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


def test_review_edge_cases_secrets_and_cards():
    r1 = classify_and_redact('{"password": "hunter2xyz"}')
    assert r1.status == "REDACTED"
    assert "hunter2xyz" not in r1.sanitized_text

    r2 = classify_and_redact("DB_PASSWORD=hunter2xyz")
    assert r2.status == "REDACTED"
    assert "hunter2xyz" not in r2.sanitized_text

    r3 = classify_and_redact("API_KEY=abcd1234efgh5678ijkl")
    assert r3.status == "REDACTED"
    assert "abcd1234efgh5678ijkl" not in r3.sanitized_text

    r4 = classify_and_redact("api_key = 'abcd1234efgh5678ijkl'")
    assert r4.status == "REDACTED"
    assert "abcd1234efgh5678ijkl" not in r4.sanitized_text

    r5 = classify_and_redact("Card 4111111111111111 should be blocked")
    assert r5.status == "BLOCKED"
    assert r5.sanitized_text == ""


def test_decimal_number_not_false_positive_phone():
    res = classify_and_redact("ty le 0.123456789 khong phai so dien thoai")
    assert res.status == "SAFE"
    assert res.sanitized_text == "ty le 0.123456789 khong phai so dien thoai"


def test_non_sensitive_numbers_and_config_not_false_positive():
    for text in [
        "Log lúc 1798441001000 ghi nhận lỗi timeout",
        "Log lúc 1798441001003 vẫn là timestamp hợp lệ Luhn",
        "Mã đơn hàng 20261228000123 cần tính chiết khấu",
        "Đơn 10.000.000.000 đ áp dụng mức chiết khấu 15%",
        "Chuỗi 10.2.3.4.5 không phải IPv4",
        "Cấu hình max_token=4096 cho yêu cầu hiện tại",
    ]:
        res = classify_and_redact(text)
        assert res.status == "SAFE", f"False positive on: {text!r} -> {res}"
        assert res.sanitized_text == text


def test_internal_ip_at_end_of_sentence_is_redacted():
    res = classify_and_redact("Kết nối tới host 10.1.2.3.")
    assert res.status == "REDACTED"
    assert res.sanitized_text == "Kết nối tới host [INTERNAL_IP_REDACTED]."
