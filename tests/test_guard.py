"""Unit tests cho Bước 1: safe_ai_pipeline.guard."""

from safe_ai_pipeline.guard import GuardResult, check_input


def test_check_input_valid():
    res = check_input("Viết hàm tính chiết khấu theo bậc thang.", max_tokens=200)
    assert isinstance(res, GuardResult)
    assert res.ok is True
    assert res.token_count > 0
    assert res.reason is None


def test_check_input_empty():
    res = check_input("   \n\t  ")
    assert res.ok is False
    assert res.token_count == 0
    assert res.reason is not None


def test_check_input_exceeds_token_limit():
    long_text = "discount " * 500
    res = check_input(long_text, max_tokens=100)
    assert res.ok is False
    assert res.token_count > 100
    assert "exceeds token limit" in (res.reason or "")


def test_check_input_invalid_max_tokens():
    res = check_input("hello", max_tokens=0)
    assert res.ok is False
    assert res.reason is not None
