"""Gọi LLM API ngoài theo chuẩn OpenAI-compatible chat completions, cấu hình bằng llm_config.toml."""

import json
import os
from pathlib import Path
import re
import tomllib
import urllib.error
import urllib.request

from safe_ai_pipeline.paths import ROOT

CONFIG_ENV = "SAP_LLM_CONFIG"
_REF = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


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


def load_providers(path: Path | None = None) -> dict[str, dict]:
    path = path or config_path()
    if not path.exists():
        return {}
    return tomllib.loads(path.read_text(encoding="utf-8")).get("providers", {})


def resolve_key(raw: str) -> str:
    """Thay ${VAR} bằng giá trị biến môi trường (sau khi nạp .env). Thiếu biến thì raise."""
    load_dotenv()

    def sub(m: re.Match) -> str:
        if m.group(1) not in os.environ or not os.environ[m.group(1)]:
            raise RuntimeError(f"api_key references ${{{m.group(1)}}} but it is not set (env or .env)")
        return os.environ[m.group(1)]

    return _REF.sub(sub, raw or "")


def _request(cfg: dict, path: str, body: dict | None) -> dict:
    key = resolve_key(cfg.get("api_key", ""))
    headers = {"Content-Type": "application/json", "User-Agent": "safe-ai-pipeline/0.1"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(cfg["base_url"].rstrip("/") + path, data=data, headers=headers,
                                 method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=cfg.get("timeout_s", 120)) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")
        try:
            detail = json.loads(detail).get("error", {}).get("message", detail)
        except (ValueError, AttributeError):
            pass
        detail = detail.replace(key, "***") if key else detail
        raise RuntimeError(f"HTTP {e.code}: {' '.join(str(detail).split())[:160]}") from None
    except urllib.error.URLError as e:
        raise RuntimeError(f"connection failed: {e.reason}") from None


def chat(cfg: dict, model: str, prompt: str) -> tuple[str, int | None, int | None]:
    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            "temperature": cfg.get("temperature", 0), "max_tokens": cfg.get("max_tokens", 2048)}
    data = _request(cfg, "/chat/completions", body)
    text = data["choices"][0]["message"].get("content") or ""
    usage = data.get("usage") or {}
    return text, usage.get("prompt_tokens"), usage.get("completion_tokens")


def list_models(cfg: dict) -> list[str]:
    return sorted(m["id"] for m in _request(cfg, "/models", None).get("data", []))


__all__ = ["chat", "config_path", "list_models", "load_dotenv", "load_providers", "resolve_key"]
