"""Bước 5: Model Runner, gọi cùng một prompt trên >= 2 model để so sánh.

Tên model có dạng <provider>:<model>:
- mock:<tên>   câu trả lời có sẵn trong samples/mock_models.json, chạy offline cho test và demo
- cli_a:<model>  CLI A, ví dụ cli_a:model-a
- cli_b:<model> CLI B, ví dụ cli_b:model-b
- <provider>:<model> LLM API ngoài khai báo trong llm_config.toml, ví dụ groq:<model-id>
Mỗi lần gọi CLI chạy trong một thư mục tạm trống, để model không đọc được file của repo.
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from safe_ai_pipeline.paths import SAMPLES_DIR
from safe_ai_pipeline.prompt import BuiltPrompt
from safe_ai_pipeline.runner import api

DEFAULT_TIMEOUT_S = 300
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


def _call_mock(name: str, prompt: BuiltPrompt) -> tuple[str, int | None, int | None]:
    models = json.loads(MOCK_FILE.read_text(encoding="utf-8"))["models"]
    if name not in models:
        raise RuntimeError(f"unknown mock model {name!r}")
    responses = models[name][prompt.template_id]
    # Lần gọi lại sau lỗi schema (prompt có <validation_errors>) dùng câu trả lời thứ hai nếu có.
    index = 1 if "<validation_errors>" in prompt.text and len(responses) > 1 else 0
    return responses[index], None, None


def _call_cli_a(name: str, prompt: BuiltPrompt, timeout_s: int) -> tuple[str, int | None, int | None]:
    exe = shutil.which("cli_a")
    if not exe:
        raise RuntimeError("cli_a CLI not found in PATH")
    with tempfile.TemporaryDirectory(prefix="sap-cli_a-") as cwd:
        proc = subprocess.run([exe, "--model", name, "--output-format", "json", "-p", prompt.text],
                              cwd=cwd, capture_output=True, text=True, timeout=timeout_s, stdin=subprocess.DEVNULL)
    if proc.returncode != 0:
        raise RuntimeError(f"cli_a exit {proc.returncode}: {_short(proc.stderr or proc.stdout)}")
    data = json.loads(proc.stdout)
    usage = data.get("usage") or {}
    return data.get("response", ""), usage.get("input_tokens"), usage.get("output_tokens")


def _call_cli_b(name: str, prompt: BuiltPrompt, timeout_s: int) -> tuple[str, int | None, int | None]:
    exe = shutil.which("cli_b")
    if not exe:
        raise RuntimeError("cli_b CLI not found in PATH")
    with tempfile.TemporaryDirectory(prefix="sap-cli_b-") as cwd:
        answer = Path(cwd) / "answer.md"
        proc = subprocess.run(
            [exe, "exec", "-m", name, "-c", "model_reasoning_effort=medium", "-s", "read-only",
             "--skip-git-repo-check", "--ephemeral", "--json", "-c", 'approval_policy="never"',
             "-o", str(answer), prompt.text],
            cwd=cwd, capture_output=True, text=True, timeout=timeout_s, stdin=subprocess.DEVNULL)
        text = answer.read_text(encoding="utf-8") if answer.exists() else ""
    if proc.returncode != 0:
        raise RuntimeError(f"cli_b exit {proc.returncode}: {_short(proc.stderr)}")
    usage = {}
    for line in proc.stdout.splitlines():
        if '"turn.completed"' in line:
            usage = json.loads(line).get("usage") or {}
    return text, usage.get("input_tokens"), usage.get("output_tokens")


def run_model(prompt: BuiltPrompt, model: str, timeout_s: int = DEFAULT_TIMEOUT_S) -> ModelOutput:
    """Gọi một model. Lỗi được ghi vào ModelOutput.error, không raise."""
    provider, _, name = model.partition(":")
    start = time.monotonic()
    try:
        if provider == "mock":
            raw, tin, tout = _call_mock(name, prompt)
        elif provider == "cli_a":
            raw, tin, tout = _call_cli_a(name, prompt, timeout_s)
        elif provider == "cli_b":
            raw, tin, tout = _call_cli_b(name, prompt, timeout_s)
        elif provider in (providers := api.load_providers()):
            raw, tin, tout = api.chat(providers[provider], name, prompt.text)
        else:
            raise RuntimeError(f"unknown provider {provider!r}")
        error = None
    except subprocess.TimeoutExpired:
        raw, tin, tout, error = "", None, None, f"timeout after {timeout_s}s"
    except Exception as e:  # noqa: BLE001 - mọi lỗi của một model đều ghi lại, model khác vẫn chạy
        raw, tin, tout, error = "", None, None, _short(f"{type(e).__name__}: {e}")
    latency_ms = int((time.monotonic() - start) * 1000)
    return ModelOutput(model, raw, latency_ms, error, tin, tout)


def run_models(prompt: BuiltPrompt, models: list[str], timeout_s: int = DEFAULT_TIMEOUT_S) -> list[ModelOutput]:
    """Gọi song song cùng một prompt trên các model, giữ thứ tự của models."""
    if len(set(models)) < 2:
        raise ValueError("run_models needs at least 2 different models")
    with ThreadPoolExecutor(max_workers=len(models)) as pool:
        return list(pool.map(lambda m: run_model(prompt, m, timeout_s), models))


__all__ = ["DEFAULT_TIMEOUT_S", "ModelOutput", "run_model", "run_models"]
