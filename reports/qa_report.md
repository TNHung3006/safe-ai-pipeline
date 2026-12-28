# Báo cáo QA/QC

Sinh tự động bởi `safe-ai-pipeline demo --pace 1` lúc 2026-12-28T07:02:43+00:00.

Đã phân loại 21/21 lần chạy. ACCEPT 15, FIX 6, REJECT 0.

| Tình huống | Model | Syntax | Logic | Ca đúng | Quyết định | Ca sai hoặc lý do |
|---|---|---|---|---|---|---|
| S4-01 | openai/gpt-oss-120b | PASS | FAIL | 11/12 | FIX | zero: expected 0, got ValueError |
| S4-01 | openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-01 | qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-02 | openai/gpt-oss-120b | PASS | FAIL | 11/12 | FIX | zero: expected 0, got ValueError |
| S4-02 | openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-02 | qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-03 | openai/gpt-oss-120b | PASS | FAIL | 11/12 | FIX | zero: expected 0, got ValueError |
| S4-03 | openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-03 | qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-04 | openai/gpt-oss-120b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-04 | openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-04 | qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-05 | openai/gpt-oss-120b | PASS | FAIL | 11/12 | FIX | zero: expected 0, got ValueError |
| S4-05 | openai/gpt-oss-20b | PASS | FAIL | 10/12 | FIX | holiday_5m: expected 750000, got 500000; holiday_cap_18: expected 1800000, got 1500000 |
| S4-05 | qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-06 | openai/gpt-oss-120b | PASS | FAIL | 11/12 | FIX | zero: expected 0, got ValueError |
| S4-06 | openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-06 | qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-07 | openai/gpt-oss-120b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-07 | openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-07 | qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
