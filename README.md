# Safe AI Coding Assistant Pipeline

CLI pipeline nhận yêu cầu coding (`generate`, `debug`, `review`), đi qua kiểm soát an toàn, prompt chuẩn hóa, so sánh ít nhất 2 model, validate JSON Schema, QA/QC theo bài toán tính chiết khấu và tự động sinh audit log.

## Cấu trúc thư mục

```text
safe-ai-pipeline/
├── src/
│   └── safe_ai_pipeline/
│       ├── __init__.py   # Entry point CLI (`safe-ai-pipeline`)
│       ├── guard/        # Bước 1: Input Guard (token / context)
│       ├── redact/       # Bước 2: Classify & Redact (SAFE / REDACTED / BLOCKED)
│       ├── prompt/       # Bước 3–4: Prompt Builder & Loader
│       ├── runner/       # Bước 5: Model Runner (so sánh >= 2 models)
│       ├── validator/    # Bước 6: JSON Schema validator & retry
│       ├── qa/           # Bước 7: Test oracle chiết khấu & Accept/Fix/Reject
│       └── audit/        # Bước 8: Audit log & AI Attribution
├── prompts/              # >= 3 template có version (v1.0, ...)
├── schemas/              # JSON Schema definitions
├── samples/              # Mock data (safe / redacted / blocked / 10 mẫu S4)
├── tests/                # Automated pytest suite
├── reports/              # Bằng chứng do pipeline tự sinh ra
├── pyproject.toml
└── uv.lock
```

## Cài đặt & Chạy bằng `uv`

```bash
# Cài đặt môi trường & dependencies từ pyproject.toml / uv.lock
uv sync

# Chạy CLI pipeline
uv run safe-ai-pipeline

# Chạy bộ kiểm thử tự động
uv run pytest
```
