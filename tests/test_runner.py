"""Bước 5: Model Runner."""

import pytest

from safe_ai_pipeline.prompt import BuiltPrompt
from safe_ai_pipeline.runner import run_model, run_models

P = BuiltPrompt("generate", "1.0", "prompt")


def test_run_models_needs_two_different_models():
    with pytest.raises(ValueError):
        run_models(P, ["mock:correct"])
    with pytest.raises(ValueError):
        run_models(P, ["mock:correct", "mock:correct"])


def test_run_models_keeps_order_and_records_errors_without_raising():
    outs = run_models(P, ["mock:buggy", "nope:x", "mock:correct"])
    assert [o.model for o in outs] == ["mock:buggy", "nope:x", "mock:correct"]
    assert outs[1].error and "unknown provider" in outs[1].error and outs[1].raw_text == ""
    assert outs[0].error is None and outs[0].raw_text.startswith("{")


def test_unknown_mock_and_missing_cli_are_errors(monkeypatch):
    assert "unknown mock model" in run_model(P, "mock:ghost").error
    monkeypatch.setattr("shutil.which", lambda name: None)
    assert "not found" in run_model(P, "cli_a:any").error
    assert "not found" in run_model(P, "cli_b:any").error


def test_model_output_dict_has_no_raw_text():
    assert "raw_text" not in run_model(P, "mock:correct").to_dict()
