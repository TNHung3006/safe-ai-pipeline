"""Gọi LLM API của bất kỳ nhà cung cấp nào hỗ trợ chuẩn OpenAI Chat Completions.

Cấu hình bằng biến môi trường hoặc tệp .env ở gốc repo (xem .env.example); biến đã có không bị .env ghi đè:
  LLM_BASE_URL    địa chỉ API, ví dụ https://<host>/v1; pipeline gọi POST <LLM_BASE_URL>/chat/completions
  LLM_API_KEY     key, bỏ trống nếu server không cần; ghi ${TÊN_BIẾN} để lấy từ một biến môi trường khác
  LLM_MODELS      ít nhất 2 model-id, cách nhau bằng dấu phẩy
  LLM_MAX_TOKENS, LLM_TEMPERATURE (none = không gửi), LLM_TIMEOUT_S   tùy chọn

Tùy chọn llm_config.toml: mục [llm] cùng ý nghĩa với các biến trên (biến môi trường được ưu tiên), khóa models,
và [providers.<tên>] để so sánh model của nhiều nhà cung cấp; model của provider đó ghi là <tên>:<model-id>.
"""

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
DOTENV_PATH = ROOT / ".env"
SETTINGS = ("base_url", "api_key", "max_tokens", "temperature", "timeout_s")
DEFAULTS = {"max_tokens": 4096, "temperature": 0.0, "timeout_s": 120.0}
_REF = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
# Mã tài khoản trong thông báo lỗi của nhà cung cấp không được vào audit log
_ACCOUNT_ID = re.compile(r"\b(org|proj|user|acct)_[A-Za-z0-9]{6,}\b")
RETRY_STATUS = {429, 500, 502, 503, 504}
MAX_HTTP_RETRIES = 4
MAX_WAIT_S = 60
# Tham số đã phải đổi cho từng (base_url, model), để các lần gọi sau không lặp lại lỗi 400
_ADAPTED: dict[tuple[str, str], dict] = {}


class ApiError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(f"HTTP {status}: {message}")
        self.status, self.message = status, message


def load_dotenv(path: Path | None = None) -> None:
    """Nạp KEY=VALUE từ .env vào os.environ, không ghi đè biến đã có."""
    path = path or DOTENV_PATH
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
        else:
            value = re.split(r"\s+#", value, maxsplit=1)[0].strip()  # chú thích cuối dòng
        os.environ.setdefault(key, value)


def config_path() -> Path:
    return Path(os.environ[CONFIG_ENV]) if os.environ.get(CONFIG_ENV) else ROOT / "llm_config.toml"


def load_config(path: Path | None = None) -> dict:
    path = path or config_path()
    return tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _typed(cfg: dict, where: str) -> dict:
    out = {**DEFAULTS, **{k: v for k, v in cfg.items() if v not in ("", None)}}
    if str(out.get("temperature")).strip().lower() == "none":
        out["temperature"] = None
    for key, cast in (("max_tokens", int), ("timeout_s", float), ("temperature", float)):
        if out.get(key) is not None:
            try:
                out[key] = cast(out[key])
            except (TypeError, ValueError):
                raise RuntimeError(f"{where}: {key} phải là số") from None
    return out


def endpoints() -> dict[str, dict]:
    """'' là LLM API mặc định (LLM_* trong môi trường hoặc .env, sau đó tới [llm] của llm_config.toml).
    Các tên khác lấy từ [providers.<tên>] của llm_config.toml."""
    load_dotenv()
    conf = load_config()
    env = {k: os.environ.get("LLM_" + k.upper(), "").strip() for k in SETTINGS}
    out = {"": _typed({**conf.get("llm", {}), **{k: v for k, v in env.items() if v}}, "LLM_*")}
    for name, cfg in conf.get("providers", {}).items():
        out[name] = _typed(cfg, f"providers.{name}")
    return out


def resolve(model: str) -> tuple[str, dict, str]:
    """Tên model -> (tên provider, cấu hình, model-id).
    '<tên>:<id>' chỉ được hiểu là provider khi <tên> có trong [providers]; còn lại cả chuỗi là model-id của LLM API
    mặc định (model-id có thể chứa dấu ':')."""
    eps = endpoints()
    prefix, sep, rest = model.partition(":")
    if sep and prefix and prefix in eps:
        return prefix, eps[prefix], rest
    return "", eps[""], model


def default_models() -> list[str]:
    load_dotenv()
    env = os.environ.get("LLM_MODELS", "")
    if env.strip():
        return [m.strip() for m in env.split(",") if m.strip()]
    return [str(m) for m in load_config().get("models", [])]


def models_source() -> str:
    load_dotenv()
    if os.environ.get("LLM_MODELS", "").strip():
        return "LLM_MODELS"
    return config_path().name if load_config().get("models") else ""


def check_models(models: list[str]) -> list[str]:
    """Kiểm trước khi chạy: mỗi provider có base_url và key đọc được. Trả về danh sách lỗi, mỗi provider một lần."""
    problems, seen = [], set()
    for model in models:
        if model.startswith("mock:"):
            continue
        try:
            name, cfg, _ = resolve(model)
        except RuntimeError as e:
            return [str(e)]
        if name in seen:
            continue
        seen.add(name)
        if not cfg.get("base_url"):
            problems.append("chưa đặt LLM_BASE_URL" if not name else f"provider '{name}' thiếu base_url")
            continue
        try:
            resolve_key(cfg.get("api_key", ""))
        except RuntimeError as e:
            problems.append(f"{'LLM_API_KEY' if not name else f'provider {name!r}'}: {e}")
    return problems


def resolve_key(raw: str) -> str:
    """Thay ${VAR} bằng giá trị biến môi trường (sau khi nạp .env). Thiếu biến thì raise."""
    load_dotenv()

    def sub(m: re.Match) -> str:
        if not os.environ.get(m.group(1)):
            raise RuntimeError(f"api_key references ${{{m.group(1)}}} but it is not set (env or .env)")
        return os.environ[m.group(1)]

    return _REF.sub(sub, str(raw or ""))


def base_url(cfg: dict) -> str:
    if not cfg.get("base_url"):
        raise RuntimeError("LLM_BASE_URL is not set (env or .env)")
    return str(cfg["base_url"]).strip().rstrip("/").removesuffix("/chat/completions").rstrip("/")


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
    headers = {"Content-Type": "application/json", "User-Agent": "safe-ai-pipeline/0.1",
               **{str(k): str(v) for k, v in cfg.get("headers", {}).items()}}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    url = base_url(cfg) + path
    for attempt in range(MAX_HTTP_RETRIES + 1):
        req = urllib.request.Request(url, data=data, headers=headers, method="POST" if body is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=cfg.get("timeout_s") or DEFAULTS["timeout_s"]) as resp:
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
            raise ApiError(e.code, _clean(str(detail), key)) from None
        except urllib.error.URLError as e:
            raise RuntimeError(f"connection failed: {e.reason}") from None
        except ValueError:
            raise RuntimeError("API response is not JSON") from None
    raise RuntimeError("unreachable")


def _body(cfg: dict, model: str, prompt: str, adapted: dict) -> dict:
    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            adapted.get("max_field", "max_tokens"): cfg.get("max_tokens") or DEFAULTS["max_tokens"]}
    if cfg.get("temperature") is not None and not adapted.get("no_temperature"):
        body["temperature"] = cfg["temperature"]
    return body


def chat(cfg: dict, model: str, prompt: str) -> tuple[str, int | None, int | None]:
    """Gửi một prompt, trả (text, prompt_tokens, completion_tokens).
    Nếu API từ chối max_tokens (đòi max_completion_tokens) hoặc temperature, đổi tham số rồi gọi lại."""
    slot = (base_url(cfg), model)
    adapted = dict(_ADAPTED.get(slot, {}))
    for _ in range(3):
        body = _body(cfg, model, prompt, adapted)
        try:
            data = _request(cfg, "/chat/completions", body)
            break
        except ApiError as e:
            msg = e.message.lower()
            if e.status == 400 and "max_completion_tokens" in msg and "max_tokens" in body:
                adapted["max_field"] = "max_completion_tokens"
            elif e.status == 400 and "temperature" in msg and "temperature" in body:
                adapted["no_temperature"] = True
            else:
                raise
            _ADAPTED[slot] = dict(adapted)
    else:
        raise RuntimeError("API rejected the request parameters")
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError("API response has no choices")
    choice = choices[0]
    if choice.get("finish_reason") == "length":
        # Hết max_tokens (thường do phần suy luận dài): đầu ra bị cắt, không phải lỗi định dạng của model
        raise RuntimeError(f"output truncated at max_tokens={cfg.get('max_tokens') or DEFAULTS['max_tokens']}")
    content = (choice.get("message") or {}).get("content") or ""
    if isinstance(content, list):  # một số API trả nội dung dạng danh sách phần văn bản
        content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
    usage = data.get("usage") or {}
    return str(content), usage.get("prompt_tokens"), usage.get("completion_tokens")


def list_models(cfg: dict) -> list[str]:
    return sorted(str(m["id"]) for m in _request(cfg, "/models", None).get("data", []) if "id" in m)


__all__ = ["ApiError", "base_url", "chat", "check_models", "config_path", "default_models", "endpoints",
           "list_models", "load_config", "load_dotenv", "models_source", "resolve", "resolve_key"]
