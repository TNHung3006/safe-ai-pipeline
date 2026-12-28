"""Đường dẫn gốc của repo, để CLI chạy được từ bất kỳ thư mục nào."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROMPTS_DIR = ROOT / "prompts"
SCHEMAS_DIR = ROOT / "schemas"
SAMPLES_DIR = ROOT / "samples"
REPORTS_DIR = ROOT / "reports"
