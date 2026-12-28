# So sánh prompt before/after

Sinh tự động bởi `safe-ai-pipeline compare` lúc 2026-12-28T05:51:34+00:00. Không retry, để so chất lượng của lần gọi đầu.

| Tình huống | Model | Version | JSON đúng schema | Lỗi schema | Ca QA đúng | Quyết định |
|---|---|---|---|---|---|---|
| safe_generate | openai/gpt-oss-120b | v0.1 | không | syntax | 0/12 | REJECT |
| safe_generate | openai/gpt-oss-20b | v0.1 | không | syntax | 0/12 | REJECT |
| safe_generate | qwen/qwen3.8-27b | v0.1 | không | syntax | 0/12 | REJECT |
| safe_generate | openai/gpt-oss-120b | v1.0 | có | - | 11/12 | FIX |
| safe_generate | openai/gpt-oss-20b | v1.0 | có | - | 9/12 | FIX |
| safe_generate | qwen/qwen3.8-27b | v1.0 | có | - | 12/12 | ACCEPT |
| redacted_debug | openai/gpt-oss-120b | v0.1 | không | syntax | 0/12 | REJECT |
| redacted_debug | openai/gpt-oss-20b | v0.1 | không | syntax | 0/12 | REJECT |
| redacted_debug | qwen/qwen3.8-27b | v0.1 | không | syntax | 0/12 | REJECT |
| redacted_debug | openai/gpt-oss-120b | v1.0 | có | - | 12/12 | ACCEPT |
| redacted_debug | openai/gpt-oss-20b | v1.0 | có | - | 12/12 | ACCEPT |
| redacted_debug | qwen/qwen3.8-27b | v1.0 | có | - | 12/12 | ACCEPT |
| safe_review | openai/gpt-oss-120b | v0.1 | không | syntax | 0/12 | REJECT |
| safe_review | openai/gpt-oss-20b | v0.1 | không | syntax | 0/12 | REJECT |
| safe_review | qwen/qwen3.8-27b | v0.1 | không | syntax | 0/12 | REJECT |
| safe_review | openai/gpt-oss-120b | v1.0 | có | - | 11/12 | FIX |
| safe_review | openai/gpt-oss-20b | v1.0 | có | - | 12/12 | ACCEPT |
| safe_review | qwen/qwen3.8-27b | v1.0 | có | - | 12/12 | ACCEPT |
