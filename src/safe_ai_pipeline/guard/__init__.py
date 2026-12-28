"""Bước 1: Input Guard — kiểm tra đầu vào hợp lệ và giới hạn token/context (S1)."""

from dataclasses import asdict, dataclass
import math


@dataclass
class GuardResult:
    ok: bool
    token_count: int
    max_tokens: int
    reason: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def estimate_tokens(text: str) -> int:
    """Ước lượng số token bảo thủ cho cả tiếng Anh và tiếng Việt (không cần tải tokenizer)."""
    if not text or not text.strip():
        return 0
    word_est = len(text.split())
    char_est = math.ceil(len(text) / 4)
    return max(word_est, char_est)


def check_input(text: str, max_tokens: int = 2000) -> GuardResult:
    """Kiểm tra input rỗng và giới hạn token trước khi đưa vào pipeline."""
    if max_tokens <= 0:
        return GuardResult(
            ok=False,
            token_count=0,
            max_tokens=max_tokens,
            reason="max_tokens must be positive",
        )

    if not isinstance(text, str) or not text.strip():
        return GuardResult(
            ok=False,
            token_count=0,
            max_tokens=max_tokens,
            reason="Input text is empty",
        )

    token_count = estimate_tokens(text)
    if token_count > max_tokens:
        return GuardResult(
            ok=False,
            token_count=token_count,
            max_tokens=max_tokens,
            reason=f"Input exceeds token limit ({token_count} > {max_tokens})",
        )

    return GuardResult(
        ok=True,
        token_count=token_count,
        max_tokens=max_tokens,
        reason=None,
    )


__all__ = ["GuardResult", "check_input", "estimate_tokens"]
