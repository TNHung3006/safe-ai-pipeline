"""Bước 2: Classify & Redact - phân loại SAFE/REDACTED/BLOCKED và che dữ liệu nhạy cảm (S3-S4)."""

from dataclasses import asdict, dataclass, field
import re
from typing import Literal

RedactionStatus = Literal["SAFE", "REDACTED", "BLOCKED"]

# Octet IPv4 hợp lệ (0-255, không có số 0 đứng đầu như 000 hay 01)
_OCTET = r"(?:0|[1-9]\d?|1\d\d|2[0-4]\d|25[0-5])"


def _luhn_valid(digits: str) -> bool:
    """Kiểm tra checksum Luhn cho dãy số thẻ viết liền."""
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


@dataclass
class RedactionResult:
    status: RedactionStatus
    sanitized_text: str
    findings: list[dict] = field(default_factory=list)
    blocked_reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


# Các mẫu dữ liệu BỊ CẤM -> BLOCKED, dừng pipeline ngay (không gọi LLM)
_BLOCKED_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "private_key",
        re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----", re.IGNORECASE),
        "Detected PEM private key header",
    ),
    (
        "db_connection_uri",
        re.compile(
            r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis)://[^/\s:@]+:[^/\s@]+@[^\s]+",
            re.IGNORECASE,
        ),
        "Detected database connection string with embedded credentials",
    ),
    (
        "aws_access_key",
        re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
        "Detected AWS access key ID",
    ),
    (
        "confidential_marker",
        re.compile(r"\b(?:CONFIDENTIAL|SECRET_DO_NOT_SHARE|TOP\s+SECRET)\b", re.IGNORECASE),
        "Detected confidential document marker",
    ),
    (
        "national_id",
        re.compile(r"\b(?:CCCD|CMND)\s*[:#-]?\s*\d{9,12}\b", re.IGNORECASE),
        "Detected national ID number (CCCD/CMND)",
    ),
    (
        "credit_card",
        re.compile(r"\b(?:\d{4}[-\s]){3}\d{4}\b"),
        "Detected 16-digit payment card number",
    ),
]

_CONTIGUOUS_CARD_RE = re.compile(r"\b[2-6]\d{12,18}\b")

# Các mẫu dữ liệu nhạy cảm mức che được -> REDACTED, thay bằng placeholder trước khi gửi LLM
# Mỗi mục: (kind, pattern, has_prefix_group, placeholder_label, ignore_numeric_only)
_REDACT_PATTERNS: list[tuple[str, re.Pattern[str], bool, str, bool]] = [
    (
        "email",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        False,
        "[EMAIL_REDACTED]",
        False,
    ),
    (
        "phone",
        # Khớp SĐT Việt Nam (03x-09x hoặc +84[3-9]x), tránh bắt nhầm số thập phân như 0.123456789
        re.compile(r"(?<!\d)(?:\+84[\s-]?|0)[3-9]\d(?:[\s.-]?\d){7,8}(?!\d)"),
        False,
        "[PHONE_REDACTED]",
        False,
    ),
    (
        "api_key",
        re.compile(
            r"(?P<prefix>\b[A-Z0-9_]*(?:api_key|token)[\"']?\s*[:=]\s*[\"']?)(?!\[[A-Z_]+_REDACTED\])(?P<val>[^\"'\s,;}\)]+)",
            re.IGNORECASE,
        ),
        True,
        "[API_KEY_REDACTED]",
        True,
    ),
    (
        "api_key",
        re.compile(r"(?P<prefix>\bBearer\s+)(?!\[[A-Z_]+_REDACTED\])(?P<val>[A-Za-z0-9._-]{12,})", re.IGNORECASE),
        True,
        "[API_KEY_REDACTED]",
        False,
    ),
    (
        "api_key",
        re.compile(r"\b(?:sk-[A-Za-z0-9_-]{8,}|ghp_[A-Za-z0-9]{10,}|FAKE_API_KEY_[A-Za-z0-9_-]+)\b"),
        False,
        "[API_KEY_REDACTED]",
        False,
    ),
    (
        "password",
        re.compile(
            r"(?P<prefix>\b[A-Z0-9_]*(?:password|passwd|secret)[\"']?\s*[:=]\s*[\"']?)(?!\[[A-Z_]+_REDACTED\])(?P<val>[^\"'\s,;}\)]+)",
            re.IGNORECASE,
        ),
        True,
        "[PASSWORD_REDACTED]",
        False,
    ),
    (
        "internal_ip",
        re.compile(
            rf"(?<!\d)(?<!\d\.)(?:10\.{_OCTET}\.{_OCTET}\.{_OCTET}"
            rf"|192\.168\.{_OCTET}\.{_OCTET}"
            rf"|172\.(?:1[6-9]|2\d|3[0-1])\.{_OCTET}\.{_OCTET})(?!\.?\d)"
        ),
        False,
        "[INTERNAL_IP_REDACTED]",
        False,
    ),
]


def classify_and_redact(text: str) -> RedactionResult:
    """Phân loại dữ liệu đầu vào (SAFE / REDACTED / BLOCKED) và che thông tin nhạy cảm."""
    if not text:
        return RedactionResult(status="SAFE", sanitized_text="", findings=[], blocked_reasons=[])

    findings: list[dict] = []
    blocked_reasons: list[str] = []

    # 1. Kiểm tra các mẫu BLOCKED trước -> nếu khớp phải dừng pipeline ngay
    for kind, pattern, reason in _BLOCKED_PATTERNS:
        matches = pattern.findall(text)
        if matches:
            findings.append(
                {
                    "kind": kind,
                    "placeholder": "[BLOCKED]",
                    "count": len(matches),
                }
            )
            blocked_reasons.append(reason)

    # Kiểm tra dãy 13-19 chữ số viết liền bằng thuật toán Luhn (tránh báo nhầm timestamp/mã đơn)
    luhn_cards = [m for m in _CONTIGUOUS_CARD_RE.findall(text) if _luhn_valid(m)]
    if luhn_cards:
        findings.append(
            {
                "kind": "credit_card",
                "placeholder": "[BLOCKED]",
                "count": len(luhn_cards),
            }
        )
        blocked_reasons.append("Detected payment card number (13-19 digits, Luhn valid)")

    if blocked_reasons:
        return RedactionResult(
            status="BLOCKED",
            sanitized_text="",
            findings=findings,
            blocked_reasons=blocked_reasons,
        )

    # 2. Thực hiện che (redact) các mẫu PII / token giả, gộp count theo kind
    sanitized = text
    finding_counts: dict[tuple[str, str], int] = {}
    for kind, pattern, has_prefix, placeholder, ignore_numeric_only in _REDACT_PATTERNS:
        if has_prefix:
            replaced_count = 0

            def _repl(m: re.Match[str], ph: str = placeholder, skip_num: bool = ignore_numeric_only) -> str:
                nonlocal replaced_count
                val = m.group("val")
                if skip_num and val.isdigit():
                    return m.group(0)
                replaced_count += 1
                return (m.group("prefix") or "") + ph

            sanitized = pattern.sub(_repl, sanitized)
            count = replaced_count
        else:
            sanitized, count = pattern.subn(placeholder, sanitized)
        if count > 0:
            key = (kind, placeholder)
            finding_counts[key] = finding_counts.get(key, 0) + count

    for (kind, placeholder), count in finding_counts.items():
        findings.append({"kind": kind, "placeholder": placeholder, "count": count})

    status: RedactionStatus = "REDACTED" if findings else "SAFE"
    return RedactionResult(
        status=status,
        sanitized_text=sanitized,
        findings=findings,
        blocked_reasons=[],
    )


__all__ = ["RedactionStatus", "RedactionResult", "classify_and_redact"]
