"""Bước 6: Structured Output, parse nghiêm JSON và kiểm theo JSON Schema, retry có giới hạn."""

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path

from jsonschema import Draft202012Validator

from safe_ai_pipeline.paths import SCHEMAS_DIR
from safe_ai_pipeline.prompt import BuiltPrompt

DEFAULT_SCHEMA = "coding_output"

# Nhóm lỗi theo tiêu chí của đề: syntax, missing field, enum, length (+ type, extra_field)
_KIND = {
    "required": "missing_field",
    "enum": "enum",
    "const": "enum",
    "maxLength": "length",
    "minLength": "length",
    "maxItems": "length",
    "minItems": "length",
    "type": "type",
    "additionalProperties": "extra_field",
}


@dataclass
class ValidationResult:
    ok: bool
    data: dict | None
    errors: list[str]
    error_types: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("data")
        return d


def load_schema(schema_name: str = DEFAULT_SCHEMA, schemas_dir: str = str(SCHEMAS_DIR)) -> dict:
    return json.loads((Path(schemas_dir) / f"{schema_name}.schema.json").read_text(encoding="utf-8"))


def _path(err) -> str:
    return "/" + "/".join(str(p) for p in err.absolute_path)


def _message(kind: str, err) -> str:
    # Không chép giá trị của model vào thông báo lỗi: thông báo đi vào audit log và prompt retry.
    if kind == "missing_field":
        name = err.message.split("'")[1] if "'" in err.message else "?"
        return f"missing_field: {_path(err)} requires '{name}'"
    if kind == "enum":
        return f"enum: {_path(err)} must be one of {err.validator_value}"
    if kind == "length":
        return f"length: {_path(err)} violates {err.validator}={err.validator_value}"
    if kind == "extra_field":
        return f"extra_field: {_path(err)} has properties not in schema"
    if kind == "type":
        return f"type: {_path(err)} must be {err.validator_value}"
    return f"other: {_path(err)} fails {err.validator}"


def validate_output(raw_text: str, schema_name: str = DEFAULT_SCHEMA, schemas_dir: str = str(SCHEMAS_DIR)) -> ValidationResult:
    """Toàn bộ raw_text (bỏ khoảng trắng đầu cuối) phải là một JSON object khớp schema."""
    text = (raw_text or "").strip()
    if text.startswith("```"):
        return ValidationResult(False, None, ["syntax: output wrapped in a markdown fence"], ["syntax"])
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        return ValidationResult(False, None, [f"syntax: {e.msg} at line {e.lineno} column {e.colno}"], ["syntax"])
    validator = Draft202012Validator(load_schema(schema_name, schemas_dir))
    errors, kinds = [], []
    for err in sorted(validator.iter_errors(data), key=lambda e: list(map(str, e.absolute_path))):
        kind = _KIND.get(err.validator, "other")
        errors.append(_message(kind, err))
        if kind not in kinds:
            kinds.append(kind)
    if errors:
        return ValidationResult(False, None, errors, kinds)
    return ValidationResult(True, data, [], [])


def retry_prompt(prompt: BuiltPrompt, errors: list[str]) -> BuiltPrompt:
    """Prompt gốc kèm danh sách lỗi, yêu cầu trả lại JSON hợp lệ."""
    listed = "\n".join(f"- {e}" for e in errors)
    text = (
        f"{prompt.text}\n\n<validation_errors>\n{listed}\n</validation_errors>\n"
        "Lần trả lời trước không hợp lệ theo schema. Trả lời lại chỉ bằng một đối tượng JSON hợp lệ."
    )
    return BuiltPrompt(prompt.template_id, prompt.version, text)


def validate_with_retry(prompt: BuiltPrompt, model: str, schema_name: str = DEFAULT_SCHEMA, max_retries: int = 1,
                        first_output=None, schemas_dir: str = str(SCHEMAS_DIR)):
    """Gọi model (hoặc dùng first_output), kiểm, nếu sai thì gọi lại tối đa max_retries lần.

    Trả về (ModelOutput cuối, ValidationResult cuối, số lần gọi model).
    latency_ms của ModelOutput trả về là tổng thời gian của mọi lần gọi.
    """
    from dataclasses import replace

    from safe_ai_pipeline.runner import run_model

    def check(out) -> ValidationResult:
        if out.error:
            return ValidationResult(False, None, [f"model_error: {out.error}"], ["model_error"])
        return validate_output(out.raw_text, schema_name, schemas_dir)

    out = first_output if first_output is not None else run_model(prompt, model)
    attempts, total_ms = 1, out.latency_ms
    result = check(out)
    while not result.ok and attempts <= max_retries:
        out = run_model(retry_prompt(prompt, result.errors), model)
        attempts += 1
        total_ms += out.latency_ms
        result = check(out)
    return replace(out, latency_ms=total_ms), result, attempts


__all__ = ["DEFAULT_SCHEMA", "ValidationResult", "load_schema", "retry_prompt", "validate_output", "validate_with_retry"]
