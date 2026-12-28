# So sánh model

Sinh tự động bởi `safe-ai-pipeline demo --models cli_a:model-a,cli_b:model-b,groq:openai/gpt-oss-120b,groq:qwen/qwen3.8-27b` lúc 2026-12-28T04:09:52+00:00.

| Model | Số lần chạy | JSON đúng ngay lần đầu | ACCEPT | FIX | REJECT | Ca QA đúng | Tổng thời gian (s) |
|---|---|---|---|---|---|---|---|
| cli_a:model-a | 3 | 3/3 | 3 | 0 | 0 | 36/36 | 47.0 |
| cli_b:model-b | 3 | 3/3 | 3 | 0 | 0 | 36/36 | 35.6 |
| groq:openai/gpt-oss-120b | 3 | 3/3 | 1 | 2 | 0 | 34/36 | 7.1 |
| groq:qwen/qwen3.8-27b | 3 | 3/3 | 3 | 0 | 0 | 36/36 | 20.0 |

| Tình huống | Redact | Model | Số lần gọi | Lỗi schema | Ca QA đúng | Quyết định | Thời gian (s) |
|---|---|---|---|---|---|---|---|
| safe_generate | SAFE | cli_a:model-a | 1 | - | 12/12 | ACCEPT | 13.4 |
| safe_generate | SAFE | cli_b:model-b | 1 | - | 12/12 | ACCEPT | 10.2 |
| safe_generate | SAFE | groq:openai/gpt-oss-120b | 1 | - | 11/12 | FIX | 1.9 |
| safe_generate | SAFE | groq:qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 1.7 |
| redacted_debug | REDACTED | cli_a:model-a | 1 | - | 12/12 | ACCEPT | 17.7 |
| redacted_debug | REDACTED | cli_b:model-b | 1 | - | 12/12 | ACCEPT | 13.7 |
| redacted_debug | REDACTED | groq:openai/gpt-oss-120b | 1 | - | 12/12 | ACCEPT | 2.9 |
| redacted_debug | REDACTED | groq:qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 2.0 |
| safe_review | SAFE | cli_a:model-a | 1 | - | 12/12 | ACCEPT | 15.8 |
| safe_review | SAFE | cli_b:model-b | 1 | - | 12/12 | ACCEPT | 11.7 |
| safe_review | SAFE | groq:openai/gpt-oss-120b | 1 | - | 11/12 | FIX | 2.3 |
| safe_review | SAFE | groq:qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 16.3 |
| blocked_debug | BLOCKED | (không gọi model) | 0 | - | - | dừng ở redact | 0.0 |
