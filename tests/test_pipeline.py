"""Ghép pipeline end-to-end với model mock."""

import json
from pathlib import Path

from safe_ai_pipeline import main, pipeline
from safe_ai_pipeline.paths import SAMPLES_DIR
from safe_ai_pipeline.runner import run_model as real_run_model

MODELS = ["mock:correct", "mock:buggy"]


def _sample(sample_id: str) -> str:
    return pipeline.find_sample(sample_id)["input"]


def test_s4_samples_cover_three_statuses_and_all_tasks():
    samples = pipeline.load_samples()
    assert [s["id"] for s in samples] == [f"S4-{i:02d}" for i in range(1, 11)]
    assert [s["expected_status"] for s in samples].count("SAFE") == 3
    assert [s["expected_status"] for s in samples].count("REDACTED") == 4
    assert [s["expected_status"] for s in samples].count("BLOCKED") == 3
    assert {s["task"] for s in samples} == {"generate", "debug", "review"}


def test_blocked_input_never_reaches_a_model(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr("safe_ai_pipeline.runner.run_model", lambda *a, **k: calls.append(a) or real_run_model(*a, **k))
    res = pipeline.run_request("debug", _sample("S4-08"), MODELS, reports_dir=tmp_path)
    assert (res["stopped_at"], res["runs"], calls) == ("redact", [], [])
    rec = json.loads((tmp_path / "audit_log.jsonl").read_text(encoding="utf-8"))
    assert rec["redaction"]["status"] == "BLOCKED" and rec["pipeline_stopped"] is True


def test_redacted_input_reaches_models_only_as_sanitized_text(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr("safe_ai_pipeline.runner.run_model", lambda p, m: seen.append(p.text) or real_run_model(p, m))
    res = pipeline.run_request("review", _sample("S4-06"), MODELS, reports_dir=tmp_path)
    assert res["redaction"]["status"] == "REDACTED" and len(seen) == 2
    assert all("fake_bearer_token_999888777" not in t and "FAKE_API_KEY_DEMO_01" not in t for t in seen)
    assert all("[API_KEY_REDACTED]" in t for t in seen)


def test_each_model_run_gets_decision_and_attributed_audit(tmp_path):
    steps = []
    res = pipeline.run_request("generate", _sample("S4-01"), MODELS, reports_dir=tmp_path,
                               on_step=lambda stage, data: steps.append(stage))
    assert [r["qa"]["decision"] for r in res["runs"]] == ["ACCEPT", "FIX"]
    assert steps == ["guard", "redact", "prompt", "models_start", "models", "validation", "qa", "audit"]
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


def test_cli_demo_runs_ten_s4_samples_and_writes_reports(tmp_path, capsys):
    assert main(["demo", "--mock", "--reports-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    for i in range(1, 11):
        assert f"S4-{i:02d}" in out
    for label in ("[1] Input Guard", "[2] Classify & Redact", "[3] Prompt Builder", "[4] Prompt Library",
                  "[5] Model Runner", "[6] JSON Schema", "[7] QA/QC Gate", "[8] Audit"):
        assert label in out
    assert "Dừng pipeline: không dựng prompt, không gọi model." in out and "→ " in out
    assert "Tổng hợp 10 yêu cầu" in out
    for name in ("model_comparison", "qa_report", "json_validation_report"):
        assert (tmp_path / f"{name}.json").exists() and (tmp_path / f"{name}.md").exists()
    red = json.loads((tmp_path / "redaction_report.json").read_text(encoding="utf-8"))
    assert (red["total_samples"], red["passed"]) == (10, 10)
    qa = json.loads((tmp_path / "qa_report.json").read_text(encoding="utf-8"))
    assert qa["runs_classified"] == qa["runs_total"] == 14  # 7 mẫu không bị chặn x 2 model
    jv = json.loads((tmp_path / "json_validation_report.json").read_text(encoding="utf-8"))
    assert jv["fixtures_detected"] == "6/6"


def test_cli_run_sample_file_stdin_compare_check_prompts(tmp_path, capsys, monkeypatch):
    import io

    assert main(["run", "S4-07", "--mock", "--reports-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "đã che password x1, internal_ip x1" in out and "mong đợi REDACTED" in out
    req = tmp_path / "yeu_cau.txt"
    req.write_text(_sample("S4-01"), encoding="utf-8")
    assert main(["run", "generate", str(req), "--mock", "--reports-dir", str(tmp_path)]) == 0
    assert "ACCEPT" in capsys.readouterr().out
    monkeypatch.setattr("sys.stdin", io.StringIO("Viết hàm calculate_discount theo quy tắc của team."))
    assert main(["run", "generate", "--mock", "--reports-dir", str(tmp_path)]) == 0
    assert "nhập trực tiếp" in capsys.readouterr().out
    assert main(["demo", "--mock", "--samples", "s4-08", "--reports-dir", str(tmp_path)]) == 0
    assert "Tổng hợp 1 yêu cầu" in capsys.readouterr().out
    assert main(["compare", "--mock", "--reports-dir", str(tmp_path)]) == 0
    data = json.loads((tmp_path / "prompt_before_after.json").read_text(encoding="utf-8"))
    assert {r["version"] for r in data["runs"]} == {"0.1", "1.0"}
    assert main(["check", str(SAMPLES_DIR / "json_fixtures" / "valid.json")]) == 0
    assert main(["check", str(SAMPLES_DIR / "json_fixtures" / "missing_field.json")]) == 1
    assert main(["prompts"]) == 0
    assert "generate" in capsys.readouterr().out


def test_cli_run_rejects_unknown_target():
    import pytest

    with pytest.raises(SystemExit):
        main(["run", "S4-99", "--mock"])


def test_cli_reports_missing_file_and_negative_values_without_traceback(capsys, tmp_path):
    import pytest

    for argv in (["run", "debug", str(tmp_path / "none.txt"), "--mock"], ["check", str(tmp_path / "none.json")],
                 ["run", "S4-01", "--mock", "--pace", "-1"], ["demo", "--mock", "--max-retries", "-2"]):
        with pytest.raises(SystemExit) as exc:
            main(argv)
        assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "không đọc được tệp" in err and "không được âm" in err and "Traceback" not in err


def test_mock_runs_default_to_reports_mock(monkeypatch, tmp_path):
    import safe_ai_pipeline.paths as paths

    seen = {}
    monkeypatch.setattr(paths, "REPORTS_DIR", tmp_path)
    monkeypatch.setattr(pipeline, "run_request", lambda *a, **k: seen.update(k) or
                        {"scenario": None, "task": "generate", "guard": {"ok": False, "token_count": 0,
                         "max_tokens": 1, "reason": "x"}, "stopped_at": "guard", "runs": []})
    assert main(["run", "S4-01", "--mock"]) == 0
    assert seen["reports_dir"] == str(tmp_path / "mock")


def test_cli_explains_missing_llm_config(capsys):
    import pytest

    with pytest.raises(SystemExit):
        main(["demo", "--models", "ghost:a,ghost:b"])
    err = capsys.readouterr().err
    assert "chưa cấu hình được LLM API" in err and "--mock" in err


def test_cli_falls_back_to_mock_when_llm_api_not_configured(tmp_path, capsys):
    assert main(["run", "S4-01", "--reports-dir", str(tmp_path)]) == 0
    captured = capsys.readouterr()
    assert "Chưa cấu hình LLM API" in captured.err and "LLM_BASE_URL" in captured.err
    assert "mock:correct" in captured.out


def test_models_command_reports_missing_config(capsys):
    assert main(["models"]) == 1
    out = capsys.readouterr().out
    assert "chưa đặt LLM_BASE_URL" in out and ".env.example" in out
