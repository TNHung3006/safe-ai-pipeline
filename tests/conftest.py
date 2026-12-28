"""Tùy chọn --write-report: ghi kết quả bộ test vào reports/test_report.md (bằng chứng do pytest sinh)."""

from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import platform
import sys

REPORT = Path(__file__).resolve().parents[1] / "reports" / "test_report.md"


def pytest_addoption(parser):
    parser.addoption("--write-report", action="store_true", help="ghi reports/test_report.md")


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    if not config.getoption("--write-report"):
        return
    per_file = defaultdict(lambda: defaultdict(int))
    for outcome in ("passed", "failed", "error", "skipped"):
        for rep in terminalreporter.stats.get(outcome, []):
            if getattr(rep, "when", "call") in ("call", "setup"):
                per_file[rep.nodeid.split("::")[0]][outcome] += 1
    total = {o: sum(f[o] for f in per_file.values()) for o in ("passed", "failed", "error", "skipped")}
    lines = [
        "# Báo cáo kiểm thử tự động\n",
        f"Sinh tự động bởi `uv run pytest --write-report` lúc {datetime.now(timezone.utc).isoformat(timespec='seconds')}, "
        f"Python {platform.python_version()}, {sys.platform}.\n",
        f"Tổng: {total['passed']} passed, {total['failed']} failed, {total['error']} error, {total['skipped']} skipped.\n",
        "| Tệp test | Passed | Failed | Error |", "|---|---|---|---|",
    ]
    for name in sorted(per_file):
        f = per_file[name]
        lines.append(f"| {name} | {f['passed']} | {f['failed']} | {f['error']} |")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_llm_config(tmp_path, monkeypatch):
    """Test không đọc .env, llm_config.toml hay biến LLM_* của máy đang chạy."""
    from safe_ai_pipeline.runner import api

    monkeypatch.setattr(api, "DOTENV_PATH", tmp_path / "no.env")
    monkeypatch.setenv(api.CONFIG_ENV, str(tmp_path / "no_llm_config.toml"))
    for key in ("BASE_URL", "API_KEY", "MODELS", "MAX_TOKENS", "TEMPERATURE", "TIMEOUT_S"):
        monkeypatch.delenv("LLM_" + key, raising=False)
    api._ADAPTED.clear()
