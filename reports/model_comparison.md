# So sánh model

Sinh tự động bởi `safe-ai-pipeline demo` lúc 2026-12-28T05:48:14+00:00.

| Model | Số lần chạy | JSON đúng ngay lần đầu | ACCEPT | FIX | REJECT | Ca QA đúng | Tổng thời gian (s) |
|---|---|---|---|---|---|---|---|
| openai/gpt-oss-120b | 3 | 3/3 | 2 | 1 | 0 | 35/36 | 7.1 |
| openai/gpt-oss-20b | 3 | 3/3 | 3 | 0 | 0 | 36/36 | 8.5 |
| qwen/qwen3.8-27b | 3 | 3/3 | 3 | 0 | 0 | 36/36 | 38.0 |

| Tình huống | Redact | Model | Số lần gọi | Lỗi schema | Ca QA đúng | Quyết định | Thời gian (s) |
|---|---|---|---|---|---|---|---|
| safe_generate | SAFE | openai/gpt-oss-120b | 1 | - | 12/12 | ACCEPT | 1.9 |
| safe_generate | SAFE | openai/gpt-oss-20b | 1 | - | 12/12 | ACCEPT | 1.9 |
| safe_generate | SAFE | qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 1.6 |
| redacted_debug | REDACTED | openai/gpt-oss-120b | 1 | - | 12/12 | ACCEPT | 3.0 |
| redacted_debug | REDACTED | openai/gpt-oss-20b | 1 | - | 12/12 | ACCEPT | 3.1 |
| redacted_debug | REDACTED | qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 1.8 |
| safe_review | SAFE | openai/gpt-oss-120b | 1 | - | 11/12 | FIX | 2.1 |
| safe_review | SAFE | openai/gpt-oss-20b | 1 | - | 12/12 | ACCEPT | 3.5 |
| safe_review | SAFE | qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 34.6 |
| blocked_debug | BLOCKED | (không gọi model) | 0 | - | - | dừng ở redact | 0.0 |
