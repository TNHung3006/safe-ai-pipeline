"""Bước 5: gọi LLM API ngoài qua llm_config.toml (server OpenAI-compatible giả, chạy local)."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import threading

import pytest

from safe_ai_pipeline.prompt import BuiltPrompt
from safe_ai_pipeline.runner import api, run_model

SEEN = {}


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
        self._send(200, {"data": [{"id": "m-b"}, {"id": "m-a"}]})

    def do_POST(self):
        SEEN["auth"] = self.headers.get("Authorization")
        SEEN["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if SEEN["body"]["model"] == "bad":
            self._send(401, {"error": {"message": "invalid key test-key-123 in organization `org_01abcdef123456`"}})
        elif SEEN["body"]["model"] == "long":
            self._send(200, {"choices": [{"message": {"content": ""}, "finish_reason": "length"}]})
        elif SEEN["body"]["model"] == "busy" and SEEN.setdefault("busy", 0) < 1:
            SEEN["busy"] += 1
            self.send_response(429)
            self.send_header("Retry-After", "0")
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            self._send(200, {"choices": [{"message": {"content": "{\"ok\": 1}"}}],
                             "usage": {"prompt_tokens": 7, "completion_tokens": 3}})


@pytest.fixture
def server(tmp_path, monkeypatch):
    httpd = HTTPServer(("127.0.0.1", 0), FakeAPI)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    cfg = tmp_path / "llm_config.toml"
    cfg.write_text(f'models = ["fake:m-a", "fake:m-b"]\n[providers.fake]\nbase_url = "http://127.0.0.1:{httpd.server_port}/v1"\n'
                   'api_key = "${FAKE_LLM_KEY}"\ntemperature = 0\nmax_tokens = 64\ntimeout_s = 5\n', encoding="utf-8")
    monkeypatch.setenv(api.CONFIG_ENV, str(cfg))
    monkeypatch.setenv("FAKE_LLM_KEY", "test-key-123")
    monkeypatch.setattr(api, "load_dotenv", lambda *a, **k: None)
    yield httpd
    httpd.shutdown()


def test_runner_calls_api_provider_from_config(server):
    out = run_model(BuiltPrompt("generate", "1.0", "hello"), "fake:m-a")
    assert (out.error, out.raw_text, out.input_tokens, out.output_tokens) == (None, '{"ok": 1}', 7, 3)
    assert SEEN["auth"] == "Bearer test-key-123"
    assert SEEN["body"]["model"] == "m-a" and SEEN["body"]["messages"][0]["content"] == "hello"


def test_http_error_is_recorded_without_leaking_key_or_account_id(server):
    out = run_model(BuiltPrompt("generate", "1.0", "hello"), "fake:bad")
    assert out.error.startswith("RuntimeError: HTTP 401") and "test-key-123" not in out.error
    assert "org_01abcdef123456" not in out.error and "org_***" in out.error


def test_rate_limit_is_retried_after_retry_after(server):
    SEEN.pop("busy", None)
    out = run_model(BuiltPrompt("generate", "1.0", "hello"), "fake:busy")
    assert (out.error, out.raw_text, SEEN["busy"]) == (None, '{"ok": 1}', 1)


def test_list_models(server):
    assert api.list_models(api.load_providers()["fake"]) == ["m-a", "m-b"]


def test_missing_env_reference_is_a_clear_error(server, monkeypatch):
    monkeypatch.delenv("FAKE_LLM_KEY")
    out = run_model(BuiltPrompt("generate", "1.0", "hello"), "fake:m-a")
    assert "${FAKE_LLM_KEY}" in out.error and "not set" in out.error


def test_dotenv_parsing_does_not_override(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('# c\nexport SAP_T1="a b"\nSAP_T2=\'x\'\nSAP_T3=keep\nnot a line\n', encoding="utf-8")
    monkeypatch.setenv("SAP_T3", "already")
    for k in ("SAP_T1", "SAP_T2"):
        monkeypatch.delenv(k, raising=False)
    api.load_dotenv(env)
    import os
    assert (os.environ["SAP_T1"], os.environ["SAP_T2"], os.environ["SAP_T3"]) == ("a b", "x", "already")
    for k in ("SAP_T1", "SAP_T2"):
        monkeypatch.delenv(k)


def test_example_config_has_no_literal_key():
    text = (api.config_path().parent / "llm_config.example.toml").read_text(encoding="utf-8")
    assert 'api_key = "${GROQ_API}"' in text


def test_default_models_and_preflight_check(server, monkeypatch):
    assert api.default_models() == ["fake:m-a", "fake:m-b"]
    assert api.check_models(["fake:m-a", "mock:correct"]) == []
    assert "chưa khai báo" in api.check_models(["ghost:x"])[0]
    monkeypatch.delenv("FAKE_LLM_KEY")
    assert "not set" in api.check_models(["fake:m-a"])[0]


def test_truncated_output_is_a_model_error(server):
    out = run_model(BuiltPrompt("generate", "1.0", "hello"), "fake:long")
    assert out.error == "RuntimeError: output truncated at max_tokens=64"
