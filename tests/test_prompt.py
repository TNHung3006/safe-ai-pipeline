"""Bước 3-4: Prompt Builder & Library."""

import pytest

from safe_ai_pipeline.pipeline import prompt_variables
from safe_ai_pipeline.prompt import build_prompt, list_templates, load_template


def test_library_has_at_least_3_versioned_templates_with_before_after():
    entries = list_templates()
    assert len({e["template_id"] for e in entries}) >= 3
    for task in ("generate", "debug", "review"):
        stages = {e["stage"] for e in entries if e["task"] == task}
        assert stages == {"before", "after"}


def test_load_latest_version_has_role_context_task_and_delimiters():
    tpl = load_template("generate")
    assert tpl.version == "1.0"
    for tag in ("<role>", "<context>", "<request>", "<task>", "<output_schema>"):
        assert tag in tpl.text
    assert set(tpl.variables) == {"business_rules", "request", "output_schema"}


def test_load_specific_and_unknown_version():
    assert load_template("debug", "0.1").variables == ["request"]
    with pytest.raises(ValueError):
        load_template("debug", "9.9")


def test_build_prompt_fills_sanitized_text_and_leaves_no_placeholder():
    tpl = load_template("review")
    built = build_prompt(tpl, "Review [EMAIL_REDACTED]", prompt_variables(tpl))
    assert "Review [EMAIL_REDACTED]" in built.text
    assert "{{" not in built.text
    assert (built.template_id, built.version) == ("review", "1.0")


def test_build_prompt_rejects_missing_and_unknown_variables():
    tpl = load_template("generate")
    with pytest.raises(ValueError, match="missing"):
        build_prompt(tpl, "x", {"business_rules": "r"})
    with pytest.raises(ValueError, match="unknown"):
        build_prompt(tpl, "x", {**prompt_variables(tpl), "extra": "y"})
