"""Bước 5: gọi LLM API chuẩn OpenAI Chat Completions (server giả chạy local, không cần mạng)."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import threading

import pytest

from safe_ai_pipeline.paths import ROOT
from safe_ai_pipeline.prompt import BuiltPrompt
from safe_ai_pipeline.runner import api, run_model

SEEN = {}
P = BuiltPrompt("generate", "1.0", "hello")


class FakeAPI(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, payload):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        SEEN["get_path"] = self.path
        self._send(200, {"data": [{"id": "m-b"}, {"id": "m-a"}]})

    def do_POST(self):
        SEEN["path"] = self.path
        SEEN["auth"] = self.headers.get("Authorization")
        SEEN["extra"] = self.headers.get("X-Extra")
        body = SEEN["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.setdefault("bodies", []).append(body)
        model = body["model"]
        if model == "bad":
            self._send(401, {"error": {"message": "invalid key test-key-123 in organization `org_01abcdef123456`"}})
        elif model == "long":
            self._send(200, {"choices": [{"message": {"content": ""}, "finish_reason": "length"}]})
        elif model == "busy" and SEEN.setdefault("busy", 0) < 1:
            SEEN["busy"] += 1
            self.send_response(429)
            self.send_header("Retry-After", "0")
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif model == "new-style" and "max_tokens" in body:
            self._send(400, {"error": {"message": "Unsupported parameter: 'max_tokens' is not supported with this "
                                                  "model. Use 'max_completion_tokens' instead."}})
        elif model == "fixed-temp" and "temperature" in body:
            self._send(400, {"error": {"message": "Unsupported value: 'temperature' does not support 0 with this model."}})
        elif model == "parts":
            self._send(200, {"choices": [{"message": {"content": [{"type": "text", "text": "{\"ok\""},
                                                                  {"type": "text", "text": ": 2}"}]}}]})
        else:
            self._send(200, {"choices": [{"message": {"content": "{\"ok\": 1}"}}],
                             "usage": {"prompt_tokens": 7, "completion_tokens": 3}})


@pytest.fixture
def server(tmp_path, monkeypatch):
    """LLM API mặc định cấu hình bằng LLM_*; thêm provider 'second' trong llm_config.toml."""
    httpd = HTTPServer(("127.0.0.1", 0), FakeAPI)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{httpd.server_port}/v1"
    cfg = tmp_path / "llm_config.toml"
    cfg.write_text(f'[providers.second]\nbase_url = "{url}"\napi_key = "${{SECOND_KEY}}"\nmax_tokens = 32\n'
                   'headers = {{ "X-Extra" = "yes" }}\n'.replace("{{", "{").replace("}}", "}"), encoding="utf-8")
    monkeypatch.setenv(api.CONFIG_ENV, str(cfg))
    monkeypatch.setenv("LLM_BASE_URL", url)
    monkeypatch.setenv("LLM_API_KEY", "${FAKE_LLM_KEY}")
    monkeypatch.setenv("LLM_MODELS", "m-a, m-b")
    monkeypatch.setenv("LLM_MAX_TOKENS", "64")
    monkeypatch.setenv("FAKE_LLM_KEY", "test-key-123")
    monkeypatch.setenv("SECOND_KEY", "second-key")
    SEEN.clear()
    yield url
    httpd.shutdown()


def test_bare_model_id_uses_default_llm_api(server):
    out = run_model(P, "m-a")
    assert (out.error, out.raw_text, out.input_tokens, out.output_tokens) == (None, '{"ok": 1}', 7, 3)
    assert SEEN["path"] == "/v1/chat/completions" and SEEN["auth"] == "Bearer test-key-123"
    assert SEEN["body"] == {"model": "m-a", "messages": [{"role": "user", "content": "hello"}],
                            "max_tokens": 64, "temperature": 0.0}


def test_named_provider_from_config_and_model_id_with_colon(server):
    out = run_model(P, "second:m-b")
    assert out.error is None and SEEN["body"]["model"] == "m-b" and SEEN["body"]["max_tokens"] == 32
    assert SEEN["auth"] == "Bearer second-key" and SEEN["extra"] == "yes"
    run_model(P, "vendor/model:7b")  # 'vendor/model' không phải provider: cả chuỗi là model-id
    assert SEEN["body"]["model"] == "vendor/model:7b" and SEEN["auth"] == "Bearer test-key-123"


def test_base_url_may_include_chat_completions_and_key_may_be_empty(server, monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", server + "/chat/completions/")
    monkeypatch.setenv("LLM_API_KEY", "")
    assert run_model(P, "m-a").error is None
    assert SEEN["path"] == "/v1/chat/completions" and SEEN["auth"] is None


def test_adapts_to_max_completion_tokens_and_fixed_temperature(server):
    assert run_model(P, "new-style").error is None
    assert "max_completion_tokens" in SEEN["body"] and "max_tokens" not in SEEN["body"]
    assert run_model(P, "fixed-temp").error is None and "temperature" not in SEEN["body"]
    SEEN["bodies"].clear()
    run_model(P, "new-style")  # đã học: lần sau gửi đúng ngay
    assert len(SEEN["bodies"]) == 1


def test_temperature_none_is_not_sent(server, monkeypatch):
    monkeypatch.setenv("LLM_TEMPERATURE", "none")
    run_model(P, "m-a")
    assert "temperature" not in SEEN["body"]


def test_content_as_list_of_parts(server):
    assert run_model(P, "parts").raw_text == '{"ok": 2}'


def test_http_error_is_recorded_without_leaking_key_or_account_id(server):
    out = run_model(P, "bad")
    assert out.error.startswith("ApiError: HTTP 401") and "test-key-123" not in out.error
    assert "org_01abcdef123456" not in out.error and "org_***" in out.error


def test_rate_limit_is_retried_after_retry_after(server):
    out = run_model(P, "busy")
    assert (out.error, out.raw_text, SEEN["busy"]) == (None, '{"ok": 1}', 1)


def test_truncated_output_is_a_model_error(server):
    assert run_model(P, "long").error == "RuntimeError: output truncated at max_tokens=64"


def test_list_models(server):
    assert api.list_models(api.endpoints()[""]) == ["m-a", "m-b"] and SEEN["get_path"] == "/v1/models"


def test_default_models_and_preflight_check(server, monkeypatch):
    assert api.default_models() == ["m-a", "m-b"] and api.models_source() == "LLM_MODELS"
    assert api.check_models(["m-a", "second:x", "mock:correct"]) == []
    monkeypatch.delenv("FAKE_LLM_KEY")
    assert "${FAKE_LLM_KEY}" in api.check_models(["m-a"])[0]
    assert "not set" in run_model(P, "m-a").error
    monkeypatch.delenv("LLM_BASE_URL")
    assert api.check_models(["m-a", "m-b"]) == ["chưa đặt LLM_BASE_URL"]
    assert "LLM_BASE_URL is not set" in run_model(P, "m-a").error


def test_config_file_is_used_when_env_is_not_set(tmp_path, monkeypatch):
    cfg = tmp_path / "llm_config.toml"
    cfg.write_text('models = ["a", "b"]\n[llm]\nbase_url = "http://x/v1"\ntemperature = "none"\n', encoding="utf-8")
    monkeypatch.setenv(api.CONFIG_ENV, str(cfg))
    assert api.default_models() == ["a", "b"] and api.models_source() == "llm_config.toml"
    assert api.endpoints()[""]["temperature"] is None
    monkeypatch.setenv("LLM_BASE_URL", "http://env/v1")
    assert api.endpoints()[""]["base_url"] == "http://env/v1"  # biến môi trường được ưu tiên


def test_dotenv_parsing_does_not_override(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('# c\nexport SAP_T1="a b"\nSAP_T2=\'x # y\'\nSAP_T3=keep\nSAP_T4=v  # chú thích\nnot a line\n',
                   encoding="utf-8")
    monkeypatch.setenv("SAP_T3", "already")
    for k in ("SAP_T1", "SAP_T2", "SAP_T4"):
        monkeypatch.delenv(k, raising=False)
    api.load_dotenv(env)
    got = tuple(os.environ[k] for k in ("SAP_T1", "SAP_T2", "SAP_T3", "SAP_T4"))
    for k in ("SAP_T1", "SAP_T2", "SAP_T4"):
        monkeypatch.delenv(k)
    assert got == ("a b", "x # y", "already", "v")


def test_example_files_hold_no_key_and_no_provider():
    env = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "LLM_BASE_URL=\n" in env and "LLM_API_KEY=\n" in env and "LLM_MODELS=\n" in env
    toml = (ROOT / "llm_config.example.toml").read_text(encoding="utf-8")
    assert all(line.startswith("#") or not line.strip() or line.startswith("[") for line in toml.splitlines())
