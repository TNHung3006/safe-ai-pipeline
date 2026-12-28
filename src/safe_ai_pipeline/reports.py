"""Sinh bằng chứng trong reports/ từ kết quả chạy pipeline (không viết tay)."""

from datetime import datetime, timezone
import json
from pathlib import Path

from safe_ai_pipeline.audit import generate_redaction_report
from safe_ai_pipeline.paths import SAMPLES_DIR
from safe_ai_pipeline.redact import classify_and_redact
from safe_ai_pipeline.validator import validate_output

FIXTURES_DIR = SAMPLES_DIR / "json_fixtures"
# Tệp mẫu -> nhóm lỗi validator phải phát hiện (4 nhóm của đề + rào markdown + bản đúng)
FIXTURE_EXPECT = {
    "valid.json": [],
    "syntax_error.txt": ["syntax"],
    "markdown_fence.txt": ["syntax"],
    "missing_field.json": ["missing_field"],
    "enum_error.json": ["enum"],
    "length_error.json": ["length"],
}


def _safe(text: str | None) -> str | None:
    """Thông báo lỗi của model hoặc CLI có thể chứa dữ liệu nhạy cảm: cho qua redact trước khi ghi."""
    if not text:
        return text
    res = classify_and_redact(text)
    return "[BLOCKED_CONTENT_REDACTED]" if res.status == "BLOCKED" else res.sanitized_text


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _runs(results: list[dict]):
    for res in results:
        for run in res["runs"]:
            yield res, run


def _sec(ms: int) -> str:
    return f"{ms / 1000:.1f}"


def _types(v: dict) -> str:
    seen = v["first_error_types"] + [t for t in v["error_types"] if t not in v["first_error_types"]]
    return ", ".join(seen) or "-"


def model_comparison(results: list[dict], models: list[str], command: str) -> tuple[dict, str]:
    rows = []
    for res, run in _runs(results):
        v, q, m = run["validation"], run["qa"], run["model_info"]
        rows.append({"scenario": res["scenario"], "task": res["task"], "redaction": res["redaction"]["status"],
                     "model": run["model"], "json_ok": v["ok"], "attempts": v["attempts"],
                     "schema_error_types": v["first_error_types"] + v["error_types"],
                     "qa_passed": q["passed"], "qa_total": q["total"], "decision": q["decision"],
                     "latency_ms": m["latency_ms"], "input_tokens": m["input_tokens"],
                     "output_tokens": m["output_tokens"], "model_error": _safe(m["error"])})
    stopped = [{"scenario": r["scenario"], "stopped_at": r["stopped_at"],
                "redaction": (r.get("redaction") or {}).get("status"),
                "blocked_reasons": (r.get("redaction") or {}).get("blocked_reasons", [])}
               for r in results if r["stopped_at"]]
    per_model = {}
    for m in models:
        mine = [r for r in rows if r["model"] == m]
        per_model[m] = {"runs": len(mine), "json_ok_first_try": sum(r["attempts"] == 1 and r["json_ok"] for r in mine),
                        "accept": sum(r["decision"] == "ACCEPT" for r in mine),
                        "fix": sum(r["decision"] == "FIX" for r in mine),
                        "reject": sum(r["decision"] == "REJECT" for r in mine),
                        "qa_cases_passed": sum(r["qa_passed"] for r in mine),
                        "qa_cases_total": sum(r["qa_total"] for r in mine),
                        "total_latency_ms": sum(r["latency_ms"] for r in mine)}
    data = {"generated_at_utc": _now(), "command": command, "models": models, "per_model": per_model,
            "runs": rows, "stopped": stopped}
    md = [f"# So sánh model\n\nSinh tự động bởi `{command}` lúc {data['generated_at_utc']}.\n",
          "| Model | Số lần chạy | JSON đúng ngay lần đầu | ACCEPT | FIX | REJECT | Ca QA đúng | Tổng thời gian (s) |",
          "|---|---|---|---|---|---|---|---|"]
    for m, s in per_model.items():
        md.append(f"| {m} | {s['runs']} | {s['json_ok_first_try']}/{s['runs']} | {s['accept']} | {s['fix']} | "
                  f"{s['reject']} | {s['qa_cases_passed']}/{s['qa_cases_total']} | {_sec(s['total_latency_ms'])} |")
    md += ["", "| Tình huống | Redact | Model | Số lần gọi | Lỗi schema | Ca QA đúng | Quyết định | Thời gian (s) |",
           "|---|---|---|---|---|---|---|---|"]
    for res, run in _runs(results):
        v, q, m = run["validation"], run["qa"], run["model_info"]
        md.append(f"| {res['scenario']} | {res['redaction']['status']} | {run['model']} | {v['attempts']} | "
                  f"{_types(v)} | {q['passed']}/{q['total']} | {q['decision']} | {_sec(m['latency_ms'])} |")
    for s in stopped:
        md.append(f"| {s['scenario']} | {s['redaction'] or '-'} | (không gọi model) | 0 | - | - | dừng ở {s['stopped_at']} | "
                  "0.0 |")
    return data, "\n".join(md) + "\n"


def qa_report(results: list[dict], command: str) -> tuple[dict, str]:
    rows = []
    for res, run in _runs(results):
        q = run["qa"]
        rows.append({"request_id": res["request_id"], "scenario": res["scenario"], "model": run["model"],
                     "syntax": "FAIL" if q["error_class"] == "SYNTAX" else "PASS",
                     "logic": "PASS" if q["error_class"] == "NONE" else ("FAIL" if q["error_class"] == "LOGIC" else "N/A"),
                     "error_class": q["error_class"], "decision": q["decision"],
                     "passed": q["passed"], "total": q["total"], "failures": q["failures"], "cases": run["cases"]})
    count = {d: sum(r["decision"] == d for r in rows) for d in ("ACCEPT", "FIX", "REJECT")}
    data = {"generated_at_utc": _now(), "command": command, "runs_total": len(rows),
            "runs_classified": sum(r["decision"] in count for r in rows), "decisions": count, "runs": rows}
    md = [f"# Báo cáo QA/QC\n\nSinh tự động bởi `{command}` lúc {data['generated_at_utc']}.\n",
          f"Đã phân loại {data['runs_classified']}/{data['runs_total']} lần chạy. "
          f"ACCEPT {count['ACCEPT']}, FIX {count['FIX']}, REJECT {count['REJECT']}.\n",
          "| Tình huống | Model | Syntax | Logic | Ca đúng | Quyết định | Ca sai hoặc lý do |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        why = "; ".join(r["failures"]) or "-"
        md.append(f"| {r['scenario']} | {r['model']} | {r['syntax']} | {r['logic']} | {r['passed']}/{r['total']} | "
                  f"{r['decision']} | {why} |")
    return data, "\n".join(md) + "\n"


def json_validation_report(results: list[dict], command: str) -> tuple[dict, str]:
    fixtures = []
    for name, want in FIXTURE_EXPECT.items():
        vr = validate_output((FIXTURES_DIR / name).read_text(encoding="utf-8"))
        fixtures.append({"fixture": name, "expected_types": want, "detected_types": vr.error_types,
                         "errors": vr.errors, "detected": vr.error_types == want})
    live = [{"scenario": res["scenario"], "model": run["model"], **run["validation"],
             "errors": [_safe(e) for e in run["validation"]["errors"]]} for res, run in _runs(results)]
    data = {"generated_at_utc": _now(), "command": command,
            "fixtures_detected": f"{sum(f['detected'] for f in fixtures)}/{len(fixtures)}",
            "fixtures": fixtures, "model_runs": live}
    md = [f"# Báo cáo JSON Schema\n\nSinh tự động bởi `{command}` lúc {data['generated_at_utc']}.\n",
          f"Tệp mẫu lỗi: phát hiện đúng {data['fixtures_detected']}.\n",
          "| Tệp mẫu | Nhóm lỗi kỳ vọng | Validator phát hiện | Thông báo |", "|---|---|---|---|"]
    for f in fixtures:
        md.append(f"| {f['fixture']} | {', '.join(f['expected_types']) or 'hợp lệ'} | "
                  f"{', '.join(f['detected_types']) or 'hợp lệ'} | {'; '.join(f['errors']) or '-'} |")
    md += ["", "| Tình huống | Model | Số lần gọi | Lỗi lần đầu | Kết quả cuối |", "|---|---|---|---|---|"]
    for r in live:
        md.append(f"| {r['scenario']} | {r['model']} | {r['attempts']} | {', '.join(r['first_error_types']) or '-'} | "
                  f"{'hợp lệ' if r['ok'] else ', '.join(r['error_types'])} |")
    return data, "\n".join(md) + "\n"


def prompt_comparison(results: list[dict], command: str) -> tuple[dict, str]:
    rows = []
    for res, run in _runs(results):
        v, q = run["validation"], run["qa"]
        rows.append({"scenario": res["base_scenario"], "task": res["task"], "version": res["version"],
                     "model": run["model"], "json_ok": v["ok"], "error_types": v["error_types"],
                     "qa_passed": q["passed"], "qa_total": q["total"], "decision": q["decision"]})
    data = {"generated_at_utc": _now(), "command": command, "retries": 0, "runs": rows}
    md = [f"# So sánh prompt before/after\n\nSinh tự động bởi `{command}` lúc {data['generated_at_utc']}. "
          "Không retry, để so chất lượng của lần gọi đầu.\n",
          "| Tình huống | Model | Version | JSON đúng schema | Lỗi schema | Ca QA đúng | Quyết định |",
          "|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['scenario']} | {r['model']} | v{r['version']} | {'có' if r['json_ok'] else 'không'} | "
                  f"{', '.join(r['error_types']) or '-'} | {r['qa_passed']}/{r['qa_total']} | {r['decision']} |")
    return data, "\n".join(md) + "\n"


def write_demo_reports(results: list[dict], models: list[str], reports_dir: str | Path, command: str) -> list[Path]:
    out = Path(reports_dir)
    written = []
    for name, (data, md) in {"model_comparison": model_comparison(results, models, command),
                             "qa_report": qa_report(results, command),
                             "json_validation_report": json_validation_report(results, command)}.items():
        _write(out / f"{name}.json", data)
        _write(out / f"{name}.md", md)
        written += [out / f"{name}.json", out / f"{name}.md"]
    written.append(Path(generate_redaction_report(str(SAMPLES_DIR / "s4_samples.json"), str(out))))
    return written


def write_prompt_reports(results: list[dict], reports_dir: str | Path, command: str) -> list[Path]:
    out = Path(reports_dir)
    data, md = prompt_comparison(results, command)
    _write(out / "prompt_before_after.json", data)
    _write(out / "prompt_before_after.md", md)
    return [out / "prompt_before_after.json", out / "prompt_before_after.md"]
