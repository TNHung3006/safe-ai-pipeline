"""Ghép 8 bước: guard -> redact -> prompt -> runner -> validator -> qa -> audit."""

import json
from pathlib import Path
import uuid

from safe_ai_pipeline.audit import record_audit
from safe_ai_pipeline.guard import check_input
from safe_ai_pipeline.paths import PROMPTS_DIR, ROOT, REPORTS_DIR, SAMPLES_DIR
from safe_ai_pipeline.prompt import PromptTemplate, build_prompt, list_templates, load_template
from safe_ai_pipeline.qa import evaluate
from safe_ai_pipeline.redact import classify_and_redact
from safe_ai_pipeline.runner import run_models
from safe_ai_pipeline.validator import load_schema, validate_with_retry

DEFAULT_MODELS = ["mock:correct", "mock:buggy"]
SCENARIOS_FILE = SAMPLES_DIR / "demo_scenarios.json"
RULES_FILE = PROMPTS_DIR / "context" / "discount_rules.txt"

_TOOLS = {"mock": "mock model (offline)", "cli_a": "CLI A", "cli_b": "CLI B"}
_PURPOSE = {
    "generate": "sinh hàm calculate_discount",
    "debug": "tìm và sửa lỗi hàm calculate_discount",
    "review": "review và chỉnh hàm calculate_discount",
}


def resolve(path: str | Path) -> Path:
    """Đường dẫn tương đối được tính từ thư mục hiện tại, nếu không có thì từ gốc repo."""
    p = Path(path)
    return p if p.is_absolute() or p.exists() else ROOT / p


def prompt_variables(template: PromptTemplate) -> dict[str, str]:
    available = {
        "business_rules": RULES_FILE.read_text(encoding="utf-8").strip(),
        "output_schema": json.dumps(load_schema(), ensure_ascii=False, indent=2),
    }
    return {k: v for k, v in available.items() if k in template.variables}


def attribution(model: str, task: str, template: PromptTemplate) -> dict:
    return {
        "tool": _TOOLS.get(model.partition(":")[0], f"LLM API ({model.partition(':')[0]}, llm_config.toml)"),
        "model": model,
        "purpose": _PURPOSE[task],
        "prompt_version": f"{template.template_id} v{template.version}",
        "ai_generated": "code, summary, issues",
        "human_edits": "none: output used as-is, decision by automated QA gate",
    }


def run_request(task: str, text: str, models: list[str], *, scenario: str | None = None, version: str | None = None,
                reports_dir: str | Path = REPORTS_DIR, max_retries: int = 1) -> dict:
    """Chạy một yêu cầu qua toàn pipeline. Mỗi model ghi một bản audit; BLOCKED ghi một bản và dừng."""
    reports_dir = str(reports_dir)
    request_id = f"{scenario or task}-{uuid.uuid4().hex[:8]}"
    base = {"request_id": request_id, "scenario": scenario, "task": task}

    guard = check_input(text)
    base["guard"] = guard.to_dict()
    if not guard.ok:
        record_audit({**base, "stage": "guard", "pipeline_stopped": True}, reports_dir)
        return {**base, "stopped_at": "guard", "runs": []}

    red = classify_and_redact(text)
    base["redaction"] = {"status": red.status, "findings": red.findings, "blocked_reasons": red.blocked_reasons}
    if red.status == "BLOCKED":
        record_audit({**base, "stage": "redact", "pipeline_stopped": True}, reports_dir)
        return {**base, "stopped_at": "redact", "runs": []}

    template = load_template(task, version)
    prompt = build_prompt(template, red.sanitized_text, prompt_variables(template))
    base["prompt"] = {"template_id": template.template_id, "version": template.version}

    runs = []
    for first in run_models(prompt, models):
        out, vr, attempts = validate_with_retry(prompt, first.model, max_retries=max_retries, first_output=first)
        qa = evaluate(task, vr.data)
        latency_ms = first.latency_ms + (out.latency_ms if attempts > 1 else 0)
        validation = {"ok": vr.ok, "errors": vr.errors, "error_types": vr.error_types, "attempts": attempts,
                      "first_error_types": [] if attempts == 1 else _first_types(first)}
        qa_part = {"decision": qa.decision, "passed": qa.passed, "total": qa.total,
                   "error_class": qa.error_class, "failures": qa.failures}
        model_part = {**out.to_dict(), "latency_ms": latency_ms}
        record_audit({**base, "stage": "qa", "models": [model_part], "validation": validation, "qa": qa_part,
                      "ai_attribution": attribution(first.model, task, template)}, reports_dir)
        runs.append({"model": first.model, "model_info": model_part, "validation": validation, "qa": qa_part,
                     "cases": qa.cases})
    return {**base, "stopped_at": None, "runs": runs}


def _first_types(first) -> list[str]:
    from safe_ai_pipeline.validator import validate_output

    if first.error:
        return ["model_error"]
    return validate_output(first.raw_text).error_types


def load_scenarios() -> list[dict]:
    return json.loads(SCENARIOS_FILE.read_text(encoding="utf-8"))


def run_demo(models: list[str], reports_dir: str | Path = REPORTS_DIR, max_retries: int = 1) -> list[dict]:
    results = []
    for sc in load_scenarios():
        text = resolve(sc["input"]).read_text(encoding="utf-8")
        res = run_request(sc["task"], text, models, scenario=sc["id"], reports_dir=reports_dir, max_retries=max_retries)
        res["kind"] = sc["kind"]
        results.append(res)
    return results


def run_prompt_comparison(models: list[str], reports_dir: str | Path = REPORTS_DIR) -> list[dict]:
    """Chạy mọi version của template trên cùng đầu vào, không retry, để so before/after ở lần gọi đầu."""
    versions: dict[str, list[str]] = {}
    for entry in list_templates():
        versions.setdefault(entry["task"], []).append(entry["version"])
    results = []
    for sc in load_scenarios():
        if sc["kind"] == "blocked":
            continue
        text = resolve(sc["input"]).read_text(encoding="utf-8")
        for v in sorted(versions[sc["task"]], key=lambda x: tuple(map(int, x.split(".")))):
            res = run_request(sc["task"], text, models, scenario=f"{sc['id']}@v{v}", version=v,
                              reports_dir=reports_dir, max_retries=0)
            res["base_scenario"], res["version"] = sc["id"], v
            results.append(res)
    return results
