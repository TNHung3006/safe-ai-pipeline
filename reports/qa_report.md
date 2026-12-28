# Báo cáo QA/QC

Sinh tự động bởi `safe-ai-pipeline demo --models cli_a:model-a,cli_b:model-b,groq:openai/gpt-oss-120b,groq:qwen/qwen3.8-27b` lúc 2026-12-28T04:09:52+00:00.

Đã phân loại 12/12 lần chạy. ACCEPT 10, FIX 2, REJECT 0.

| Tình huống | Model | Syntax | Logic | Ca đúng | Quyết định | Ca sai hoặc lý do |
|---|---|---|---|---|---|---|
| safe_generate | cli_a:model-a | PASS | PASS | 12/12 | ACCEPT | - |
| safe_generate | cli_b:model-b | PASS | PASS | 12/12 | ACCEPT | - |
| safe_generate | groq:openai/gpt-oss-120b | PASS | FAIL | 11/12 | FIX | zero: expected 0, got ValueError |
| safe_generate | groq:qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| redacted_debug | cli_a:model-a | PASS | PASS | 12/12 | ACCEPT | - |
| redacted_debug | cli_b:model-b | PASS | PASS | 12/12 | ACCEPT | - |
| redacted_debug | groq:openai/gpt-oss-120b | PASS | PASS | 12/12 | ACCEPT | - |
| redacted_debug | groq:qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
| safe_review | cli_a:model-a | PASS | PASS | 12/12 | ACCEPT | - |
| safe_review | cli_b:model-b | PASS | PASS | 12/12 | ACCEPT | - |
| safe_review | groq:openai/gpt-oss-120b | PASS | FAIL | 11/12 | FIX | zero: expected 0, got ValueError |
| safe_review | groq:qwen/qwen3.8-27b | PASS | PASS | 12/12 | ACCEPT | - |
