"""Bước 6: JSON Schema validator và retry."""

from pathlib import Path

import pytest

from safe_ai_pipeline.prompt import BuiltPrompt
from safe_ai_pipeline.reports import FIXTURE_EXPECT
from safe_ai_pipeline.validator import retry_prompt, validate_output, validate_with_retry

FIXTURES = Path(__file__).resolve().parents[1] / "samples" / "json_fixtures"


@pytest.mark.parametrize("name,expected", FIXTURE_EXPECT.items())
def test_fixtures_detect_the_4_error_kinds(name, expected):
    vr = validate_output((FIXTURES / name).read_text(encoding="utf-8"))
    assert vr.error_types == expected
    assert vr.ok is (expected == [])


def test_error_messages_do_not_copy_model_values():
    vr = validate_output((FIXTURES / "length_error.json").read_text(encoding="utf-8"))
    assert "quá dài" not in " ".join(vr.errors)


def test_non_object_and_extra_field():
    assert validate_output("[1, 2]").error_types == ["type"]
    valid = (FIXTURES / "valid.json").read_text(encoding="utf-8")
    assert "extra_field" in validate_output(valid.replace('"task"', '"note": "x", "task"', 1)).error_types


def test_retry_prompt_lists_errors():
    p = retry_prompt(BuiltPrompt("generate", "1.0", "BASE"), ["syntax: x"])
    assert p.text.startswith("BASE") and "<validation_errors>" in p.text and "- syntax: x" in p.text


def test_retry_fixes_fenced_output_and_rejects_after_limit():
    p = BuiltPrompt("generate", "1.0", "prompt")
    out, vr, attempts = validate_with_retry(p, "mock:fence_then_ok")
    assert (vr.ok, attempts) == (True, 2)
    out, vr, attempts = validate_with_retry(p, "mock:invalid", max_retries=1)
    assert (vr.ok, attempts, vr.error_types) == (False, 2, ["missing_field"])
    out, vr, attempts = validate_with_retry(p, "mock:invalid", max_retries=0)
    assert attempts == 1


def test_retry_latency_is_total_of_all_calls(monkeypatch):
    from safe_ai_pipeline.runner import ModelOutput

    calls = iter([ModelOutput("m", "x", 100), ModelOutput("m", "y", 250), ModelOutput("m", "z", 400)])
    monkeypatch.setattr("safe_ai_pipeline.runner.run_model", lambda p, m: next(calls))
    out, vr, attempts = validate_with_retry(BuiltPrompt("generate", "1.0", "p"), "m", max_retries=2)
    assert (attempts, out.latency_ms, out.raw_text) == (3, 750, "z")
