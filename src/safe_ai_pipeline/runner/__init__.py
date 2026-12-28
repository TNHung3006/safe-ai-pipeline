"""Bước 5: Model Runner, gọi cùng một prompt trên >= 2 model để so sánh.

Tên model:
- <model-id>          model của LLM API mặc định (LLM_BASE_URL, LLM_API_KEY trong .env hoặc biến môi trường)
- <tên>:<model-id>    model của provider khai báo ở [providers.<tên>] trong llm_config.toml
- mock:<tên>          câu trả lời có sẵn trong samples/mock_models.json, chạy offline cho test và demo
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
import json
import time

from safe_ai_pipeline.paths import SAMPLES_DIR
from safe_ai_pipeline.prompt import BuiltPrompt
from safe_ai_pipeline.runner import api

MOCK_FILE = SAMPLES_DIR / "mock_models.json"


@dataclass
class ModelOutput:
    model: str
    raw_text: str
    latency_ms: int
    error: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("raw_text")
        return d


def _short(text: str, limit: int = 200) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def is_mock(model: str) -> bool:
    return model.startswith("mock:")


def _call_mock(name: str, prompt: BuiltPrompt) -> tuple[str, int | None, int | None]:
    models = json.loads(MOCK_FILE.read_text(encoding="utf-8"))["models"]
    if name not in models:
        raise RuntimeError(f"unknown mock model {name!r}")
    responses = models[name][prompt.template_id]
    # Lần gọi lại sau lỗi schema (prompt có <validation_errors>) dùng câu trả lời thứ hai nếu có.
    index = 1 if "<validation_errors>" in prompt.text and len(responses) > 1 else 0
    return responses[index], None, None


def run_model(prompt: BuiltPrompt, model: str) -> ModelOutput:
    """Gọi một model. Lỗi được ghi vào ModelOutput.error, không raise."""
    start = time.monotonic()
    try:
        if is_mock(model):
            raw, tin, tout = _call_mock(model.removeprefix("mock:"), prompt)
        else:
            _, cfg, model_id = api.resolve(model)
            raw, tin, tout = api.chat(cfg, model_id, prompt.text)
        error = None
    except Exception as e:  # noqa: BLE001 - mọi lỗi của một model đều ghi lại, model khác vẫn chạy
        raw, tin, tout, error = "", None, None, _short(f"{type(e).__name__}: {e}")
    latency_ms = int((time.monotonic() - start) * 1000)
    return ModelOutput(model, raw, latency_ms, error, tin, tout)


def run_models(prompt: BuiltPrompt, models: list[str]) -> list[ModelOutput]:
    """Gọi song song cùng một prompt trên các model, giữ thứ tự của models."""
    if len(set(models)) < 2:
        raise ValueError("run_models needs at least 2 different models")
    with ThreadPoolExecutor(max_workers=len(models)) as pool:
        return list(pool.map(lambda m: run_model(prompt, m), models))


__all__ = ["ModelOutput", "is_mock", "run_model", "run_models"]
