"""Bước 7: QA/QC gate với test oracle chiết khấu."""

import os

import pytest

from safe_ai_pipeline.qa import check_code_safety, evaluate, run_cases
from safe_ai_pipeline.qa.oracle import CASES, reference_discount

GOOD = '''HOLIDAYS = {(1, 1), (30, 4), (1, 5), (2, 9)}

def calculate_discount(order_value, order_date):
    if order_value < 0:
        raise ValueError("negative")
    day, month, _ = (int(p) for p in order_date.split("/"))
    rate = 15 if order_value >= 10_000_000 else 10 if order_value >= 5_000_000 else 5 if order_value >= 1_000_000 else 0
    if order_value >= 1_000_000 and (day, month) in HOLIDAYS:
        rate += 5
    return order_value * min(rate, 18) // 100
'''


@pytest.mark.parametrize("value,date,want", [
    (999_999, "15/03/2027", 0), (1_000_000, "15/03/2027", 50_000), (5_000_000, "15/03/2027", 500_000),
    (10_000_000, "15/03/2027", 1_500_000), (1_000_000, "01/01/2027", 100_000), (999_999, "30/04/2027", 0),
    (10_000_000, "02/09/2027", 1_800_000), (1_234_567, "15/03/2027", 61_728), (4_999_999, "15/03/2027", 249_999),
])
def test_oracle_matches_hand_computed_acceptance_cases(value, date, want):
    assert reference_discount(value, date) == want


def test_oracle_negative_raises():
    with pytest.raises(ValueError):
        reference_discount(-1, "15/03/2027")


def test_cases_cover_required_business_cases():
    names = {c[0] for c in CASES}
    assert {"below_1m", "exact_1m", "exact_5m", "exact_10m", "holiday_1m", "holiday_cap_18", "negative"} <= names


def test_correct_code_is_accepted():
    r = evaluate("generate", {"task": "generate", "code": GOOD})
    assert (r.decision, r.passed, r.total, r.error_class) == ("ACCEPT", len(CASES), len(CASES), "NONE")


def test_missing_cap_is_fix_with_logic_error():
    r = evaluate("debug", {"task": "debug", "code": GOOD.replace("min(rate, 18)", "rate")})
    assert (r.decision, r.error_class, r.syntax_ok, r.logic_ok) == ("FIX", "LOGIC", True, False)
    assert r.failures == ["holiday_cap_18: expected 1800000, got 2000000"]


def test_mostly_wrong_code_is_rejected():
    r = evaluate("generate", {"task": "generate", "code": "def calculate_discount(v, d):\n    return 1\n"})
    assert (r.decision, r.error_class) == ("REJECT", "LOGIC")


def test_float_result_is_not_accepted():
    r = evaluate("generate", {"task": "generate", "code": GOOD.replace("// 100", "/ 100")})
    assert r.decision != "ACCEPT"


@pytest.mark.parametrize("code,reason", [
    ("import os\ndef calculate_discount(v, d):\n    return 0\n", "import not allowed: os"),
    ("import subprocess\n", "import not allowed: subprocess"),
    ("def calculate_discount(v, d):\n    return open('x')\n", "call not allowed: open"),
    ("def calculate_discount(v, d):\n    return ().__class__\n", "dunder attribute not allowed: __class__"),
    ("def calculate_discount(v, d:\n", "syntax error in code: line 1"),
    ("f = open\ndef calculate_discount(v, d):\n    return f('x')\n", "call not allowed: open"),
    ("g = __import__\n", "call not allowed: __import__"),
    ("def calculate_discount(v, d):\n    return __builtins__['open']('x')\n", "dunder name not allowed: __builtins__"),
    # Đường tới os qua thuộc tính của module được import
    ("import dataclasses\ndef calculate_discount(v, d):\n    return dataclasses.sys.modules['os'].getcwd()\n",
     "import not allowed: dataclasses"),
    ("import typing\n", "import not allowed: typing"),
    ("from typing import sys\n", "import not allowed: typing.sys"),
    ("from typing import get_type_hints\n", "import not allowed: typing.get_type_hints"),
    ("from re import enum\n", "import not allowed: re"),
    ("from math import *\n", "import not allowed: math.*"),
    ("from . import x\n", "import not allowed: ."),
    # Đường tới builtins qua frame của generator, không cần import
    ("def calculate_discount(v, d):\n    return (x for x in []).gi_frame.f_builtins\n", "attribute not allowed: f_builtins"),
    ("def calculate_discount(v, d):\n    return v.exec('x')\n", "attribute not allowed: exec"),
])
def test_unsafe_or_broken_code_is_not_run(code, reason):
    assert check_code_safety(code) == reason
    r = evaluate("generate", {"task": "generate", "code": code})
    assert (r.decision, r.error_class) == ("REJECT", "SYNTAX")


def test_infinite_loop_and_missing_function_are_rejected():
    assert evaluate("generate", {"task": "generate", "code": "def calculate_discount(v, d):\n    while True:\n        pass\n"}).failures[0].startswith("timeout")
    assert evaluate("generate", {"task": "generate", "code": "x = 1\n"}).failures == ["calculate_discount is not defined"]


def test_invalid_output_and_task_mismatch_are_rejected():
    assert evaluate("generate", None).decision == "REJECT"
    assert evaluate("review", {"task": "generate", "code": GOOD}).decision == "REJECT"


def test_code_that_exits_early_is_rejected_not_crashing():
    code = "raise SystemExit(0)\ndef calculate_discount(v, d):\n    return 0\n"
    r = evaluate("generate", {"task": "generate", "code": code})
    assert (r.decision, r.error_class) == ("REJECT", "SYNTAX")
    assert r.failures == ["code exited before the test harness finished"]


def test_main_guard_is_allowed_and_not_executed():
    code = GOOD + "\nif __name__ == \"__main__\":\n    print(calculate_discount(1, \"01/01/2027\"))\n"
    assert evaluate("generate", {"task": "generate", "code": code}).decision == "ACCEPT"


def test_allowed_imports_still_run():
    code = ("import math\nfrom datetime import datetime\nfrom decimal import Decimal, ROUND_FLOOR\n"
            "from typing import Optional\n" + GOOD.replace("def calculate_discount(order_value, order_date):",
                                                         "def calculate_discount(order_value: int, order_date: str) -> Optional[int]:"))
    assert check_code_safety(code) is None
    assert evaluate("generate", {"task": "generate", "code": code}).decision == "ACCEPT"


POSIX_USER = os.name != "nt" and os.geteuid() != 0


@pytest.mark.skipif(not POSIX_USER, reason="giới hạn resource chỉ có trên Linux/macOS, root không bị giới hạn")
def test_harness_limits_hold_even_if_static_check_is_bypassed():
    # run_cases không qua kiểm tĩnh: giả lập code đã lọt qua bước 1
    escape = "import dataclasses\nos = dataclasses.sys.modules['os']\n"
    spawn = escape + "def calculate_discount(v, d):\n    return os.system('exit 3')\n"
    results, reason = run_cases(spawn)
    assert reason is None and results[0]["got"] != 3 << 8  # không tạo được tiến trình con
    write = escape + "def calculate_discount(v, d):\n    return os.write(os.open('f', os.O_WRONLY | os.O_CREAT), b'x')\n"
    results, reason = run_cases(write)
    assert reason is None and results[0]["got"] == "OSError"  # không ghi được tệp
