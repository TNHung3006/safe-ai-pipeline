# So sánh model

Sinh tự động bởi `safe-ai-pipeline demo` lúc 2026-12-28T04:41:29+00:00.

| Model | Số lần chạy | JSON đúng ngay lần đầu | ACCEPT | FIX | REJECT | Ca QA đúng | Tổng thời gian (s) |
|---|---|---|---|---|---|---|---|
| groq:openai/gpt-oss-120b | 3 | 3/3 | 1 | 2 | 0 | 34/36 | 8.2 |
| groq:openai/gpt-oss-20b | 3 | 3/3 | 2 | 1 | 0 | 33/36 | 15.0 |
| groq:qwen/qwen3.8-27b | 3 | 3/3 | 3 | 0 | 0 | 36/36 | 47.8 |

| Tình huống | Redact | Model | Số lần gọi | Lỗi schema | Ca QA đúng | Quyết định | Thời gian (s) |
|---|---|---|---|---|---|---|---|
| safe_generate | SAFE | groq:openai/gpt-oss-120b | 1 | - | 11/12 | FIX | 2.0 |
| safe_generate | SAFE | groq:openai/gpt-oss-20b | 1 | - | 9/12 | FIX | 2.2 |
| safe_generate | SAFE | groq:qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 1.8 |
| redacted_debug | REDACTED | groq:openai/gpt-oss-120b | 1 | - | 12/12 | ACCEPT | 3.3 |
| redacted_debug | REDACTED | groq:openai/gpt-oss-20b | 1 | - | 12/12 | ACCEPT | 3.3 |
| redacted_debug | REDACTED | groq:qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 10.1 |
| safe_review | SAFE | groq:openai/gpt-oss-120b | 1 | - | 11/12 | FIX | 2.9 |
| safe_review | SAFE | groq:openai/gpt-oss-20b | 1 | - | 12/12 | ACCEPT | 9.5 |
| safe_review | SAFE | groq:qwen/qwen3.8-27b | 1 | - | 12/12 | ACCEPT | 35.9 |
| blocked_debug | BLOCKED | (không gọi model) | 0 | - | - | dừng ở redact | 0.0 |
