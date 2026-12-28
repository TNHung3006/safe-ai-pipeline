# So sánh prompt before/after

Sinh tự động bởi `safe-ai-pipeline compare` lúc 2026-12-28T09:15:09+00:00. Không retry, để so chất lượng của lần gọi đầu.

| Tình huống | Model | Version | JSON đúng schema | Lỗi schema | Ca QA đúng | Quyết định |
|---|---|---|---|---|---|---|
| S4-01 | openai/gpt-oss-120b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-01 | openai/gpt-oss-20b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-01 | qwen/qwen3.8-27b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-01 | openai/gpt-oss-120b | v1.0 | có | - | 11/12 | FIX |
| S4-01 | openai/gpt-oss-20b | v1.0 | có | - | 12/12 | ACCEPT |
| S4-01 | qwen/qwen3.8-27b | v1.0 | có | - | 12/12 | ACCEPT |
| S4-02 | openai/gpt-oss-120b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-02 | openai/gpt-oss-20b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-02 | qwen/qwen3.8-27b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-02 | openai/gpt-oss-120b | v1.0 | có | - | 11/12 | FIX |
| S4-02 | openai/gpt-oss-20b | v1.0 | có | - | 12/12 | ACCEPT |
| S4-02 | qwen/qwen3.8-27b | v1.0 | có | - | 12/12 | ACCEPT |
| S4-03 | openai/gpt-oss-120b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-03 | openai/gpt-oss-20b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-03 | qwen/qwen3.8-27b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-03 | openai/gpt-oss-120b | v1.0 | có | - | 12/12 | ACCEPT |
| S4-03 | openai/gpt-oss-20b | v1.0 | không | model_error | 0/12 | REJECT |
| S4-03 | qwen/qwen3.8-27b | v1.0 | có | - | 12/12 | ACCEPT |
| S4-04 | openai/gpt-oss-120b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-04 | openai/gpt-oss-20b | v0.1 | không | model_error | 0/12 | REJECT |
| S4-04 | qwen/qwen3.8-27b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-04 | openai/gpt-oss-120b | v1.0 | có | - | 12/12 | ACCEPT |
| S4-04 | openai/gpt-oss-20b | v1.0 | có | - | 12/12 | ACCEPT |
| S4-04 | qwen/qwen3.8-27b | v1.0 | có | - | 12/12 | ACCEPT |
| S4-05 | openai/gpt-oss-120b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-05 | openai/gpt-oss-20b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-05 | qwen/qwen3.8-27b | v0.1 | không | model_error | 0/12 | REJECT |
| S4-05 | openai/gpt-oss-120b | v1.0 | có | - | 11/12 | FIX |
| S4-05 | openai/gpt-oss-20b | v1.0 | không | model_error | 0/12 | REJECT |
| S4-05 | qwen/qwen3.8-27b | v1.0 | có | - | 12/12 | ACCEPT |
| S4-06 | openai/gpt-oss-120b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-06 | openai/gpt-oss-20b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-06 | qwen/qwen3.8-27b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-06 | openai/gpt-oss-120b | v1.0 | có | - | 11/12 | FIX |
| S4-06 | openai/gpt-oss-20b | v1.0 | không | model_error | 0/12 | REJECT |
| S4-06 | qwen/qwen3.8-27b | v1.0 | có | - | 12/12 | ACCEPT |
| S4-07 | openai/gpt-oss-120b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-07 | openai/gpt-oss-20b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-07 | qwen/qwen3.8-27b | v0.1 | không | syntax | 0/12 | REJECT |
| S4-07 | openai/gpt-oss-120b | v1.0 | có | - | 11/12 | FIX |
| S4-07 | openai/gpt-oss-20b | v1.0 | không | model_error | 0/12 | REJECT |
| S4-07 | qwen/qwen3.8-27b | v1.0 | có | - | 12/12 | ACCEPT |
