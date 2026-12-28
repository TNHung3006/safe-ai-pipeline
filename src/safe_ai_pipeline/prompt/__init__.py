"""Bước 3-4: Prompt Builder & Prompt Library (template có version, biến {{name}})."""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
from typing import Literal

from safe_ai_pipeline.paths import PROMPTS_DIR

Task = Literal["generate", "debug", "review"]
_VAR = re.compile(r"\{\{\s*([a-z_][a-z0-9_]*)\s*\}\}")
_TAG = re.compile(r"</?([a-z_]+)>")


@dataclass
class PromptTemplate:
    template_id: str
    task: str
    version: str
    text: str
    variables: list[str]

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("text")
        return d


@dataclass
class BuiltPrompt:
    template_id: str
    version: str
    text: str


def _version_key(version: str) -> tuple[int, ...]:
    return tuple(int(p) for p in version.split("."))


def list_templates(prompts_dir: str = str(PROMPTS_DIR)) -> list[dict]:
    """Đọc mục lục prompts/library.json."""
    return json.loads((Path(prompts_dir) / "library.json").read_text(encoding="utf-8"))


def load_template(task: Task, version: str | None = None, prompts_dir: str = str(PROMPTS_DIR)) -> PromptTemplate:
    """Nạp template theo task; version None nghĩa là bản mới nhất."""
    entries = [e for e in list_templates(prompts_dir) if e["task"] == task]
    if not entries:
        raise ValueError(f"no template for task {task!r}")
    if version is None:
        entry = max(entries, key=lambda e: _version_key(e["version"]))
    else:
        matches = [e for e in entries if e["version"] == version]
        if not matches:
            raise ValueError(f"no template {task!r} version {version!r}")
        entry = matches[0]
    text = (Path(prompts_dir) / entry["file"]).read_text(encoding="utf-8")
    variables = list(dict.fromkeys(_VAR.findall(text)))
    return PromptTemplate(entry["template_id"], entry["task"], entry["version"], text, variables)


def escape_tags(text: str, tags: set[str]) -> str:
    return re.sub(r"<(/?)(" + "|".join(map(re.escape, sorted(tags))) + r")>", r"&lt;\1\2&gt;", text) if tags else text


def build_prompt(template: PromptTemplate, sanitized_text: str, variables: dict[str, str] | None = None) -> BuiltPrompt:
    """Điền biến vào template. sanitized_text là đầu ra của redact và điền vào {{request}}.

    Thẻ phân cách của template (ví dụ </request>) xuất hiện trong yêu cầu được đổi thành &lt;...&gt;, để yêu cầu không
    đóng được khối <request> và chèn chỉ dẫn ra ngoài. Thiếu hoặc thừa biến thì raise ValueError.
    """
    values = dict(variables or {})
    if "request" in values:
        raise ValueError("pass the request as sanitized_text, not in variables")
    values["request"] = escape_tags(sanitized_text, set(_TAG.findall(template.text)) | {"validation_errors"})
    needed = set(template.variables)
    missing = sorted(needed - values.keys())
    extra = sorted(values.keys() - needed - {"request"})
    if missing:
        raise ValueError(f"missing variables: {', '.join(missing)}")
    if extra:
        raise ValueError(f"unknown variables: {', '.join(extra)}")
    text = _VAR.sub(lambda m: values[m.group(1)], template.text)
    return BuiltPrompt(template.template_id, template.version, text)


__all__ = ["BuiltPrompt", "PromptTemplate", "build_prompt", "escape_tags", "list_templates", "load_template"]
