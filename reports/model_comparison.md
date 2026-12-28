# So sánh model

Sinh tự động bởi `safe-ai-pipeline demo --pace 1` lúc 2026-12-28T08:52:26+00:00.

| Model | Số lần chạy | JSON đúng ngay lần đầu | ACCEPT | FIX | REJECT | Ca QA đúng | Tổng thời gian (s) |
|---|---|---|---|---|---|---|---|
| openai/gpt-oss-120b | 7 | 7/7 | 4 | 3 | 0 | 81/84 | 43.9 |
| openai/gpt-oss-20b | 7 | 6/7 | 7 | 0 | 0 | 84/84 | 108.0 |
| qwen/qwen3.8-27b | 7 | 7/7 | 7 | 0 | 0 | 84/84 | 37.3 |

| Tình huống | Redact | Model | Số lần gọi | Lỗi schema | Ca QA đúng | Quyết định | Thời gian (s) |
|---|---|---|---|---|---|---|---|
| S4-01 | SAFE | openai/gpt-oss-120b | 1 | - | 11/12 | FIX | 2.6 |
| S4-01 | SAFE | openai/gpt-oss-20b | 1 | - | 12/12 | ACCEPT | 2.8 |
| S4-01 | SAFE | qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 3.2 |
| S4-02 | SAFE | openai/gpt-oss-120b | 1 | - | 11/12 | FIX | 6.5 |
| S4-02 | SAFE | openai/gpt-oss-20b | 2 | model_error | 12/12 | ACCEPT | 26.0 |
| S4-02 | SAFE | qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 5.7 |
| S4-03 | SAFE | openai/gpt-oss-120b | 1 | - | 12/12 | ACCEPT | 8.5 |
| S4-03 | SAFE | openai/gpt-oss-20b | 1 | - | 12/12 | ACCEPT | 24.7 |
| S4-03 | SAFE | qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 4.5 |
| S4-04 | REDACTED | openai/gpt-oss-120b | 1 | - | 12/12 | ACCEPT | 13.3 |
| S4-04 | REDACTED | openai/gpt-oss-20b | 1 | - | 12/12 | ACCEPT | 6.8 |
| S4-04 | REDACTED | qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 8.3 |
| S4-05 | REDACTED | openai/gpt-oss-120b | 1 | - | 12/12 | ACCEPT | 4.3 |
| S4-05 | REDACTED | openai/gpt-oss-20b | 1 | - | 12/12 | ACCEPT | 22.4 |
| S4-05 | REDACTED | qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 4.3 |
| S4-06 | REDACTED | openai/gpt-oss-120b | 1 | - | 12/12 | ACCEPT | 3.7 |
| S4-06 | REDACTED | openai/gpt-oss-20b | 1 | - | 12/12 | ACCEPT | 4.4 |
| S4-06 | REDACTED | qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 2.6 |
| S4-07 | REDACTED | openai/gpt-oss-120b | 1 | - | 11/12 | FIX | 5.1 |
| S4-07 | REDACTED | openai/gpt-oss-20b | 1 | - | 12/12 | ACCEPT | 20.9 |
| S4-07 | REDACTED | qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 8.7 |
| S4-08 | BLOCKED | (không gọi model) | 0 | - | - | dừng ở redact | 0.0 |
| S4-09 | BLOCKED | (không gọi model) | 0 | - | - | dừng ở redact | 0.0 |
| S4-10 | BLOCKED | (không gọi model) | 0 | - | - | dừng ở redact | 0.0 |
