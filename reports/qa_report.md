# Báo cáo QA/QC

Sinh tự động bởi `safe-ai-pipeline demo` lúc 2026-12-28T04:41:29+00:00.

Đã phân loại 9/9 lần chạy. ACCEPT 6, FIX 3, REJECT 0.

| Tình huống | Model | Syntax | Logic | Ca đúng | Quyết định | Ca sai hoặc lý do |
|---|---|---|---|---|---|---|
| safe_generate | groq:openai/gpt-oss-120b | PASS | FAIL | 11/12 | FIX | zero: expected 0, got ValueError |
| safe_generate | groq:openai/gpt-oss-20b | PASS | FAIL | 9/12 | FIX | holiday_1m: expected 100000, got 50000; holiday_5m: expected 750000, got 500000; holiday_cap_18: expected 1800000, got 1500000 |
| safe_generate | groq:qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| redacted_debug | groq:openai/gpt-oss-120b | PASS | PASS | 12/12 | ACCEPT | - |
| redacted_debug | groq:openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| redacted_debug | groq:qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| safe_review | groq:openai/gpt-oss-120b | PASS | FAIL | 11/12 | FIX | zero: expected 0, got ValueError |
| safe_review | groq:openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| safe_review | groq:qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
