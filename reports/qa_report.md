# Báo cáo QA/QC

Sinh tự động bởi `safe-ai-pipeline demo` lúc 2026-12-28T05:48:14+00:00.

Đã phân loại 9/9 lần chạy. ACCEPT 8, FIX 1, REJECT 0.

| Tình huống | Model | Syntax | Logic | Ca đúng | Quyết định | Ca sai hoặc lý do |
|---|---|---|---|---|---|---|
| safe_generate | openai/gpt-oss-120b | PASS | PASS | 12/12 | ACCEPT | - |
| safe_generate | openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| safe_generate | qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| redacted_debug | openai/gpt-oss-120b | PASS | PASS | 12/12 | ACCEPT | - |
| redacted_debug | openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| redacted_debug | qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| safe_review | openai/gpt-oss-120b | PASS | FAIL | 11/12 | FIX | zero: expected 0, got ValueError |
| safe_review | openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| safe_review | qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
