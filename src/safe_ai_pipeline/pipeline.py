"""Ghép 8 bước: guard -> redact -> prompt -> runner -> validator -> qa -> audit."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from typing import Callable
import uuid

from safe_ai_pipeline.audit import record_audit
from safe_ai_pipeline.guard import check_input
from safe_ai_pipeline.paths import PROMPTS_DIR, ROOT, REPORTS_DIR, SAMPLES_DIR
from safe_ai_pipeline.prompt import PromptTemplate, build_prompt, list_templates, load_template
from safe_ai_pipeline.qa import evaluate
from safe_ai_pipeline.redact import classify_and_redact
from safe_ai_pipeline.runner import run_models
from safe_ai_pipeline.validator import load_schema, validate_with_retry

MOCK_MODELS = ["mock:correct", "mock:buggy"]
SAMPLES_FILE = SAMPLES_DIR / "s4_samples.json"
RULES_FILE = PROMPTS_DIR / "context" / "discount_rules.txt"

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
        "tool": "mock model (offline)" if model.startswith("mock:") else "LLM API",
        "model": model,
        "purpose": _PURPOSE[task],
        "prompt_version": f"{template.template_id} v{template.version}",
        "ai_generated": "code, summary, issues",
        "human_edits": "none: output used as-is, decision by automated QA gate",
    }


Step = Callable[[str, object], None]


def _noop(stage: str, data: object) -> None:
    pass


def run_request(task: str, text: str, models: list[str], *, scenario: str | None = None, version: str | None = None,
                reports_dir: str | Path = REPORTS_DIR, max_retries: int = 1, on_step: Step | None = None) -> dict:
    """Chạy một yêu cầu qua toàn pipeline. Mỗi model ghi một bản audit; BLOCKED ghi một bản và dừng.
    on_step(stage, data) được gọi ngay sau mỗi bước để CLI in tiến trình."""
    step = on_step or _noop
    reports_dir = str(reports_dir)
    request_id = f"{scenario or task}-{uuid.uuid4().hex[:8]}"
    base = {"request_id": request_id, "scenario": scenario, "task": task}

    guard = check_input(text)
    base["guard"] = guard.to_dict()
    step("guard", base["guard"])
    if not guard.ok:
        step("audit", {"records": 1, "path": record_audit({**base, "stage": "guard", "pipeline_stopped": True},
                                                          reports_dir), "stopped_at": "guard"})
        return {**base, "stopped_at": "guard", "runs": []}

    red = classify_and_redact(text)
    base["redaction"] = {"status": red.status, "findings": red.findings, "blocked_reasons": red.blocked_reasons}
    step("redact", {**base["redaction"], "sanitized_text": red.sanitized_text})
    if red.status == "BLOCKED":
        step("audit", {"records": 1, "path": record_audit({**base, "stage": "redact", "pipeline_stopped": True},
                                                          reports_dir), "stopped_at": "redact"})
        return {**base, "stopped_at": "redact", "runs": []}

    template = load_template(task, version)
    prompt = build_prompt(template, red.sanitized_text, prompt_variables(template))
    base["prompt"] = {"template_id": template.template_id, "version": template.version}
    step("prompt", {**base["prompt"], "chars": len(prompt.text), "variables": template.variables})

    step("models_start", list(models))
    firsts = run_models(prompt, models)
    step("models", [o.to_dict() for o in firsts])

    with ThreadPoolExecutor(max_workers=len(firsts)) as pool:  # gọi lại khi sai schema chạy song song giữa các model
        checked = list(pool.map(lambda f: validate_with_retry(prompt, f.model, max_retries=max_retries,
                                                              first_output=f), firsts))
    validations = []
    for first, (out, vr, attempts) in zip(firsts, checked):
        validations.append({"ok": vr.ok, "errors": vr.errors, "error_types": vr.error_types, "attempts": attempts,
                            "first_error_types": [] if attempts == 1 else _first_types(first)})
    step("validation", [(f.model, v) for f, v in zip(firsts, validations)])

    qas = [evaluate(task, vr.data) for _, vr, _ in checked]
    qa_parts = [{"decision": q.decision, "passed": q.passed, "total": q.total, "error_class": q.error_class,
                 "failures": q.failures} for q in qas]
    step("qa", [(f.model, q) for f, q in zip(firsts, qa_parts)])

    runs, path = [], ""
    for first, (out, _, _), validation, qa, qa_part in zip(firsts, checked, validations, qas, qa_parts):
        model_part = out.to_dict()
        path = record_audit({**base, "stage": "qa", "models": [model_part], "validation": validation, "qa": qa_part,
                             "ai_attribution": attribution(first.model, task, template)}, reports_dir)
        runs.append({"model": first.model, "model_info": model_part, "validation": validation, "qa": qa_part,
                     "cases": qa.cases})
    step("audit", {"records": len(runs), "path": path, "stopped_at": None})
    return {**base, "stopped_at": None, "runs": runs}


def _first_types(first) -> list[str]:
    from safe_ai_pipeline.validator import validate_output

    if first.error:
        return ["model_error"]
    return validate_output(first.raw_text).error_types


def load_samples() -> list[dict]:
    """10 yêu cầu thô của bộ mẫu S4: id, task, expected_status, description, input."""
    return json.loads(SAMPLES_FILE.read_text(encoding="utf-8"))


def find_sample(sample_id: str) -> dict | None:
    return next((s for s in load_samples() if s["id"].lower() == sample_id.strip().lower()), None)


def run_demo(models: list[str], reports_dir: str | Path = REPORTS_DIR, max_retries: int = 1,
             only: list[str] | None = None, on_sample: Callable[[dict], Step | None] | None = None) -> list[dict]:
    """Chạy các mẫu S4 qua toàn pipeline. on_sample(sample) trả về hàm on_step cho mẫu đó (để in tiến trình)."""
    wanted = {x.lower() for x in only} if only else None
    results = []
    for sample in load_samples():
        if wanted and sample["id"].lower() not in wanted:
            continue
        step = on_sample(sample) if on_sample else None
        res = run_request(sample["task"], sample["input"], models, scenario=sample["id"], reports_dir=reports_dir,
                          max_retries=max_retries, on_step=step)
        res["expected_status"], res["input"] = sample["expected_status"], sample["id"]
        results.append(res)
    return results


def run_prompt_comparison(models: list[str], reports_dir: str | Path = REPORTS_DIR) -> list[dict]:
    """Chạy mọi version của template trên cùng đầu vào, không retry, để so before/after ở lần gọi đầu."""
    versions: dict[str, list[str]] = {}
    for entry in list_templates():
        versions.setdefault(entry["task"], []).append(entry["version"])
    results = []
    for sample in load_samples():
        if sample["expected_status"] == "BLOCKED":
            continue
        for v in sorted(versions[sample["task"]], key=lambda x: tuple(map(int, x.split(".")))):
            res = run_request(sample["task"], sample["input"], models, scenario=f"{sample['id']}@v{v}", version=v,
                              reports_dir=reports_dir, max_retries=0)
            res["base_scenario"], res["version"], res["input"] = sample["id"], v, sample["id"]
            results.append(res)
    return results
