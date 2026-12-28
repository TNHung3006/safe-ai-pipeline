# So sánh model

Sinh tự động bởi `safe-ai-pipeline demo --pace 1` lúc 2026-12-28T07:02:43+00:00.

| Model | Số lần chạy | JSON đúng ngay lần đầu | ACCEPT | FIX | REJECT | Ca QA đúng | Tổng thời gian (s) |
|---|---|---|---|---|---|---|---|
| openai/gpt-oss-120b | 7 | 7/7 | 2 | 5 | 0 | 79/84 | 15.2 |
| openai/gpt-oss-20b | 7 | 5/7 | 6 | 1 | 0 | 82/84 | 124.1 |
| qwen/qwen3.8-27b | 7 | 7/7 | 7 | 0 | 0 | 84/84 | 22.0 |

| Tình huống | Redact | Model | Số lần gọi | Lỗi schema | Ca QA đúng | Quyết định | Thời gian (s) |
|---|---|---|---|---|---|---|---|
| S4-01 | SAFE | openai/gpt-oss-120b | 1 | - | 11/12 | FIX | 1.9 |
| S4-01 | SAFE | openai/gpt-oss-20b | 1 | - | 12/12 | ACCEPT | 2.2 |
| S4-01 | SAFE | qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 1.7 |
| S4-02 | SAFE | openai/gpt-oss-120b | 1 | - | 11/12 | FIX | 2.1 |
| S4-02 | SAFE | openai/gpt-oss-20b | 1 | - | 12/12 | ACCEPT | 5.0 |
| S4-02 | SAFE | qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 1.4 |
| S4-03 | SAFE | openai/gpt-oss-120b | 1 | - | 11/12 | FIX | 2.1 |
| S4-03 | SAFE | openai/gpt-oss-20b | 1 | - | 12/12 | ACCEPT | 9.0 |
| S4-03 | SAFE | qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 1.3 |
| S4-04 | REDACTED | openai/gpt-oss-120b | 1 | - | 12/12 | ACCEPT | 1.7 |
| S4-04 | REDACTED | openai/gpt-oss-20b | 2 | model_error | 12/12 | ACCEPT | 41.3 |
| S4-04 | REDACTED | qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 10.2 |
| S4-05 | REDACTED | openai/gpt-oss-120b | 1 | - | 11/12 | FIX | 1.8 |
| S4-05 | REDACTED | openai/gpt-oss-20b | 1 | - | 10/12 | FIX | 2.3 |
| S4-05 | REDACTED | qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 1.7 |
| S4-06 | REDACTED | openai/gpt-oss-120b | 1 | - | 11/12 | FIX | 2.7 |
| S4-06 | REDACTED | openai/gpt-oss-20b | 2 | model_error | 12/12 | ACCEPT | 47.4 |
| S4-06 | REDACTED | qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 3.9 |
| S4-07 | REDACTED | openai/gpt-oss-120b | 1 | - | 12/12 | ACCEPT | 2.8 |
| S4-07 | REDACTED | openai/gpt-oss-20b | 1 | - | 12/12 | ACCEPT | 16.9 |
| S4-07 | REDACTED | qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 1.7 |
| S4-08 | BLOCKED | (không gọi model) | 0 | - | - | dừng ở redact | 0.0 |
| S4-09 | BLOCKED | (không gọi model) | 0 | - | - | dừng ở redact | 0.0 |
| S4-10 | BLOCKED | (không gọi model) | 0 | - | - | dừng ở redact | 0.0 |
