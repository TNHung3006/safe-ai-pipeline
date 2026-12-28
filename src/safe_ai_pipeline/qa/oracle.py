"""Test oracle cho bài toán chiết khấu, tính bằng số nguyên để tránh lỗi làm tròn số thực."""

HOLIDAYS = {(1, 1), (30, 4), (1, 5), (2, 9)}
CAP_PERCENT = 18


def reference_discount(order_value: int, order_date: str) -> int:
    if order_value < 0:
        raise ValueError("order_value must not be negative")
    day, month, _year = (int(part) for part in order_date.split("/"))
    if order_value >= 10_000_000:
        rate = 15
    elif order_value >= 5_000_000:
        rate = 10
    elif order_value >= 1_000_000:
        rate = 5
    else:
        rate = 0
    if order_value >= 1_000_000 and (day, month) in HOLIDAYS:
        rate += 5
    return order_value * min(rate, CAP_PERCENT) // 100


# (tên, order_value, order_date); đủ các ca của đề: 999.999, 1tr, 5tr, 10tr, holiday, cap 18%, âm
CASES = [
    ("below_1m", 999_999, "15/03/2027"),
    ("exact_1m", 1_000_000, "15/03/2027"),
    ("round_down", 1_234_567, "15/03/2027"),
    ("just_below_5m", 4_999_999, "15/03/2027"),
    ("exact_5m", 5_000_000, "15/03/2027"),
    ("exact_10m", 10_000_000, "15/03/2027"),
    ("holiday_1m", 1_000_000, "01/01/2027"),
    ("holiday_below_1m", 999_999, "30/04/2027"),
    ("holiday_5m", 5_000_000, "01/05/2027"),
    ("holiday_cap_18", 10_000_000, "02/09/2027"),
    ("zero", 0, "15/03/2027"),
    ("negative", -1, "15/03/2027"),
]


def expected(order_value: int, order_date: str) -> int | str:
    """Giá trị kỳ vọng, hoặc 'ValueError' nếu hàm phải báo lỗi."""
    try:
        return reference_discount(order_value, order_date)
    except ValueError:
        return "ValueError"
