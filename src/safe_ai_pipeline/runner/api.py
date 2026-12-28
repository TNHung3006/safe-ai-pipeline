"""Gọi LLM API ngoài theo chuẩn OpenAI-compatible chat completions, cấu hình bằng llm_config.toml."""

import json
import os
from pathlib import Path
import re
import time
import tomllib
import urllib.error
import urllib.request

from safe_ai_pipeline.paths import ROOT

CONFIG_ENV = "SAP_LLM_CONFIG"
_REF = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
# Mã tài khoản trong thông báo lỗi của provider (Groq, OpenAI) không được vào audit log
_ACCOUNT_ID = re.compile(r"\b(org|proj|user|acct)_[A-Za-z0-9]{6,}\b")
RETRY_STATUS = {429, 500, 502, 503, 504}
MAX_HTTP_RETRIES = 4
MAX_WAIT_S = 60


def load_dotenv(path: Path = ROOT / ".env") -> None:
    """Nạp KEY=VALUE từ .env vào os.environ, không ghi đè biến đã có."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.removeprefix("export ").partition("=")
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        os.environ.setdefault(key, value)


def config_path() -> Path:
    if os.environ.get(CONFIG_ENV):
        return Path(os.environ[CONFIG_ENV])
    local = ROOT / "llm_config.toml"
    return local if local.exists() else ROOT / "llm_config.example.toml"


def load_config(path: Path | None = None) -> dict:
    path = path or config_path()
    if not path.exists():
        return {}
    return tomllib.loads(path.read_text(encoding="utf-8"))


def load_providers(path: Path | None = None) -> dict[str, dict]:
    return load_config(path).get("providers", {})


def default_models(path: Path | None = None) -> list[str]:
    return list(load_config(path).get("models", []))


def check_models(models: list[str]) -> list[str]:
    """Kiểm trước khi chạy: provider có trong cấu hình và key đã đặt. Trả về danh sách lỗi."""
    providers, problems = load_providers(), []
    for provider in dict.fromkeys(m.partition(":")[0] for m in models):  # mỗi provider báo một lần
        if provider == "mock":
            continue
        if provider not in providers:
            problems.append(f"provider '{provider}' chưa khai báo trong {config_path().name}")
            continue
        try:
            resolve_key(providers[provider].get("api_key", ""))
        except RuntimeError as e:
            problems.append(f"provider '{provider}': {e}")
    return problems


def resolve_key(raw: str) -> str:
    """Thay ${VAR} bằng giá trị biến môi trường (sau khi nạp .env). Thiếu biến thì raise."""
    load_dotenv()

    def sub(m: re.Match) -> str:
        if m.group(1) not in os.environ or not os.environ[m.group(1)]:
            raise RuntimeError(f"api_key references ${{{m.group(1)}}} but it is not set (env or .env)")
        return os.environ[m.group(1)]

    return _REF.sub(sub, raw or "")


def _clean(detail: str, key: str) -> str:
    detail = detail.replace(key, "***") if key else detail
    return _ACCOUNT_ID.sub(lambda m: f"{m.group(1)}_***", " ".join(detail.split()))[:160]


def _wait_s(err: urllib.error.HTTPError, attempt: int) -> float:
    try:
        return min(float(err.headers.get("retry-after", "")), MAX_WAIT_S)
    except ValueError:
        return min(2.0 ** (attempt + 1), MAX_WAIT_S)


def _request(cfg: dict, path: str, body: dict | None) -> dict:
    """Gọi API; lỗi 429 và 5xx được chờ rồi gọi lại tối đa MAX_HTTP_RETRIES lần (theo Retry-After nếu có)."""
    key = resolve_key(cfg.get("api_key", ""))
    headers = {"Content-Type": "application/json", "User-Agent": "safe-ai-pipeline/0.1"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    url = cfg["base_url"].rstrip("/") + path
    for attempt in range(MAX_HTTP_RETRIES + 1):
        req = urllib.request.Request(url, data=data, headers=headers, method="POST" if body is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=cfg.get("timeout_s", 120)) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in RETRY_STATUS and attempt < MAX_HTTP_RETRIES:
                time.sleep(_wait_s(e, attempt))
                continue
            detail = e.read().decode("utf-8", "replace")
            try:
                detail = json.loads(detail).get("error", {}).get("message", detail)
            except (ValueError, AttributeError):
                pass
            raise RuntimeError(f"HTTP {e.code}: {_clean(str(detail), key)}") from None
        except urllib.error.URLError as e:
            raise RuntimeError(f"connection failed: {e.reason}") from None
    raise RuntimeError("unreachable")


def chat(cfg: dict, model: str, prompt: str) -> tuple[str, int | None, int | None]:
    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            "temperature": cfg.get("temperature", 0), "max_tokens": cfg.get("max_tokens", 4096)}
    data = _request(cfg, "/chat/completions", body)
    choice = data["choices"][0]
    if choice.get("finish_reason") == "length":
        # Hết max_tokens (thường do phần suy luận dài): đầu ra bị cắt, không phải lỗi định dạng của model
        raise RuntimeError(f"output truncated at max_tokens={body['max_tokens']}")
    text = choice["message"].get("content") or ""
    usage = data.get("usage") or {}
    return text, usage.get("prompt_tokens"), usage.get("completion_tokens")


def list_models(cfg: dict) -> list[str]:
    return sorted(m["id"] for m in _request(cfg, "/models", None).get("data", []))


__all__ = ["chat", "check_models", "config_path", "default_models", "list_models", "load_config", "load_dotenv",
           "load_providers", "resolve_key"]
