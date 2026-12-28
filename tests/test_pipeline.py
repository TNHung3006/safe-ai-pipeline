"""Ghép pipeline end-to-end với model mock."""

import json
from pathlib import Path

from safe_ai_pipeline import main, pipeline
from safe_ai_pipeline.paths import SAMPLES_DIR
from safe_ai_pipeline.runner import run_model as real_run_model

MODELS = ["mock:correct", "mock:buggy"]


def _read(name: str) -> str:
    return (SAMPLES_DIR / name).read_text(encoding="utf-8")


def test_blocked_input_never_reaches_a_model(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr("safe_ai_pipeline.runner.run_model", lambda *a, **k: calls.append(a) or real_run_model(*a, **k))
    res = pipeline.run_request("debug", _read("blocked_secret.txt"), MODELS, reports_dir=tmp_path)
    assert (res["stopped_at"], res["runs"], calls) == ("redact", [], [])
    rec = json.loads((tmp_path / "audit_log.jsonl").read_text(encoding="utf-8"))
    assert rec["redaction"]["status"] == "BLOCKED" and rec["pipeline_stopped"] is True


def test_redacted_input_reaches_models_only_as_sanitized_text(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr("safe_ai_pipeline.runner.run_model", lambda p, m: seen.append(p.text) or real_run_model(p, m))
    res = pipeline.run_request("debug", _read("requests/debug_discount_redacted.txt"), MODELS, reports_dir=tmp_path)
    assert res["redaction"]["status"] == "REDACTED" and len(seen) == 2
    assert all("dev.mock@example.com" not in t and "FAKE_API_KEY_DEMO_42" not in t for t in seen)
    assert all("[EMAIL_REDACTED]" in t for t in seen)


def test_each_model_run_gets_decision_and_attributed_audit(tmp_path):
    res = pipeline.run_request("generate", _read("safe_discount.txt"), MODELS, reports_dir=tmp_path)
    assert [r["qa"]["decision"] for r in res["runs"]] == ["ACCEPT", "FIX"]
    lines = (tmp_path / "audit_log.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    for line in lines:
        rec = json.loads(line)
        assert rec["prompt"] == {"template_id": "generate", "version": "1.0"}
        assert {"tool", "model", "purpose", "human_edits"} <= rec["ai_attribution"].keys()
        assert "raw_text" not in rec["models"][0]


def test_guard_stops_oversized_input(tmp_path):
    res = pipeline.run_request("generate", "x " * 5000, MODELS, reports_dir=tmp_path)
    assert res["stopped_at"] == "guard" and res["runs"] == []


def test_cli_demo_writes_all_reports(tmp_path, capsys):
    assert main(["demo", "--mock", "--reports-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "BLOCKED" in out and "Dừng pipeline, không gọi model" in out and "ACCEPT" in out
    for name in ("model_comparison", "qa_report", "json_validation_report"):
        assert (tmp_path / f"{name}.json").exists() and (tmp_path / f"{name}.md").exists()
    assert (tmp_path / "redaction_report.json").exists()
    qa = json.loads((tmp_path / "qa_report.json").read_text(encoding="utf-8"))
    assert qa["runs_classified"] == qa["runs_total"] == 6
    jv = json.loads((tmp_path / "json_validation_report.json").read_text(encoding="utf-8"))
    assert jv["fixtures_detected"] == "6/6"


def test_cli_run_compare_check_prompts(tmp_path, capsys):
    assert main(["run", "debug", str(SAMPLES_DIR / "requests" / "debug_discount_redacted.txt"), "--mock",
                 "--reports-dir", str(tmp_path)]) == 0
    assert "đã che email x1, api_key x1" in capsys.readouterr().out
    assert main(["compare", "--mock", "--reports-dir", str(tmp_path)]) == 0
    data = json.loads((tmp_path / "prompt_before_after.json").read_text(encoding="utf-8"))
    assert {r["version"] for r in data["runs"]} == {"0.1", "1.0"}
    assert main(["check", str(SAMPLES_DIR / "json_fixtures" / "valid.json")]) == 0
    assert main(["check", str(SAMPLES_DIR / "json_fixtures" / "missing_field.json")]) == 1
    assert main(["prompts"]) == 0
    assert "generate" in capsys.readouterr().out


def test_mock_runs_default_to_reports_mock(monkeypatch, tmp_path):
    import safe_ai_pipeline.paths as paths

    seen = {}
    monkeypatch.setattr(paths, "REPORTS_DIR", tmp_path)
    monkeypatch.setattr(pipeline, "run_request", lambda *a, **k: seen.update(k) or
                        {"scenario": None, "task": "generate", "guard": {"ok": False, "token_count": 0,
                         "max_tokens": 1, "reason": "x"}, "stopped_at": "guard", "runs": []})
    assert main(["run", "generate", str(SAMPLES_DIR / "safe_discount.txt"), "--mock"]) == 0
    assert seen["reports_dir"] == str(tmp_path / "mock")


def test_cli_explains_missing_llm_config(capsys):
    import pytest

    with pytest.raises(SystemExit):
        main(["demo", "--models", "ghost:a,ghost:b"])
    err = capsys.readouterr().err
    assert "chưa cấu hình được LLM API" in err and "--mock" in err


def test_cli_falls_back_to_mock_when_llm_api_not_configured(tmp_path, monkeypatch, capsys):
    cfg = tmp_path / "llm_config.toml"
    cfg.write_text('models = ["x:a", "x:b"]\n[providers.x]\nbase_url = "http://127.0.0.1:9"\napi_key = "${SAP_NO_SUCH_KEY}"\n',
                   encoding="utf-8")
    monkeypatch.setenv("SAP_LLM_CONFIG", str(cfg))
    monkeypatch.delenv("SAP_NO_SUCH_KEY", raising=False)
    monkeypatch.setattr("safe_ai_pipeline.runner.api.load_dotenv", lambda *a, **k: None)
    assert main(["run", "generate", str(SAMPLES_DIR / "safe_discount.txt"), "--reports-dir", str(tmp_path)]) == 0
    captured = capsys.readouterr()
    assert "Chưa cấu hình LLM API" in captured.err and "mock:correct" in captured.out
