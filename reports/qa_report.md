# Báo cáo QA/QC

Sinh tự động bởi `safe-ai-pipeline demo --pace 1` lúc 2026-12-28T08:52:26+00:00.

Đã phân loại 21/21 lần chạy. ACCEPT 18, FIX 3, REJECT 0.

| Tình huống | Model | Syntax | Logic | Ca đúng | Quyết định | Ca sai hoặc lý do |
|---|---|---|---|---|---|---|
| S4-01 | openai/gpt-oss-120b | PASS | FAIL | 11/12 | FIX | zero: expected 0, got ValueError |
| S4-01 | openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-01 | qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-02 | openai/gpt-oss-120b | PASS | FAIL | 11/12 | FIX | zero: expected 0, got ValueError |
| S4-02 | openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-02 | qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-03 | openai/gpt-oss-120b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-03 | openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-03 | qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-04 | openai/gpt-oss-120b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-04 | openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-04 | qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-05 | openai/gpt-oss-120b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-05 | openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-05 | qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-06 | openai/gpt-oss-120b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-06 | openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-06 | qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-07 | openai/gpt-oss-120b | PASS | FAIL | 11/12 | FIX | zero: expected 0, got ValueError |
| S4-07 | openai/gpt-oss-20b | PASS | PASS | 12/12 | ACCEPT | - |
| S4-07 | qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
