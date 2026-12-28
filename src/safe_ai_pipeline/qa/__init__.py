"""Bước 7: QA/QC Gate, chạy code của model với test oracle chiết khấu và ra quyết định Accept/Fix/Reject.

Phân loại mỗi lần chạy theo Session 6:
- SYNTAX: đầu ra không qua validator, code không parse được, không an toàn, không có hàm, hoặc treo.
- LOGIC: code chạy được nhưng sai ít nhất một ca của oracle.
- NONE: đúng mọi ca.
Quyết định: đúng 100% ca là ACCEPT; đúng từ 50% là FIX; còn lại hoặc lỗi SYNTAX là REJECT.
"""

import ast
from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Literal

from safe_ai_pipeline.qa.oracle import CASES, expected

Decision = Literal["ACCEPT", "FIX", "REJECT"]
RUN_TIMEOUT_S = 10
FIX_THRESHOLD = 0.5
_ALLOWED_IMPORTS = {"math", "datetime", "decimal", "fractions", "typing", "dataclasses", "functools", "re"}
_BLOCKED_CALLS = {"eval", "exec", "compile", "open", "__import__", "input", "breakpoint", "globals", "locals",
                  "vars", "getattr", "setattr", "delattr"}
_ALLOWED_DUNDER = {"__name__"}  # cho phép khối if __name__ == "__main__": (harness đặt __name__ khác "__main__")
_HARNESS = Path(__file__).with_name("_harness.py")


@dataclass
class QAResult:
    decision: Decision
    passed: int
    total: int
    failures: list[str]
    error_class: Literal["NONE", "SYNTAX", "LOGIC"] = "NONE"
    syntax_ok: bool = True
    logic_ok: bool = True
    cases: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _reject(reason: str) -> QAResult:
    return QAResult("REJECT", 0, len(CASES), [reason], "SYNTAX", False, False)


def check_code_safety(code: str) -> str | None:
    """Kiểm tĩnh trước khi chạy. Trả về lý do từ chối, hoặc None nếu được chạy."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return f"syntax error in code: line {e.lineno}"
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [(node.module or "").split(".")[0]]
        else:
            names = []
        bad = [n for n in names if n not in _ALLOWED_IMPORTS]
        if bad:
            return f"import not allowed: {', '.join(bad)}"
        # Chặn cả tham chiếu (f = open; f(...)), không chỉ lời gọi trực tiếp
        if isinstance(node, ast.Name) and node.id in _BLOCKED_CALLS:
            return f"call not allowed: {node.id}"
        if isinstance(node, ast.Name) and node.id.startswith("__") and node.id not in _ALLOWED_DUNDER:
            return f"dunder name not allowed: {node.id}"
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return f"dunder attribute not allowed: {node.attr}"
    return None


def run_cases(code: str) -> tuple[list[dict] | None, str | None]:
    """Chạy code trong subprocess `python -I` có timeout, trong thư mục tạm."""
    with tempfile.TemporaryDirectory(prefix="sap-qa-") as tmp:
        code_path, cases_path = Path(tmp, "model_code.py"), Path(tmp, "cases.json")
        code_path.write_text(code, encoding="utf-8")
        cases_path.write_text(json.dumps([[n, v, d] for n, v, d in CASES]), encoding="utf-8")
        try:
            env = {"PYTHONHASHSEED": "0"}
            if os.environ.get("SYSTEMROOT"):  # Windows cần SYSTEMROOT để khởi động Python
                env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
            proc = subprocess.run([sys.executable, "-I", str(_HARNESS), str(code_path), str(cases_path)],
                                  cwd=tmp, capture_output=True, text=True, timeout=RUN_TIMEOUT_S,
                                  env=env, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return None, f"timeout after {RUN_TIMEOUT_S}s"
    if proc.returncode != 0:
        last = (proc.stderr.strip().splitlines() or ["?"])[-1]
        return None, f"code crashed on load: {last[:120]}"
    try:
        out = json.loads(proc.stdout.strip().splitlines()[-1])
        if not isinstance(out, dict) or not ("fatal" in out or isinstance(out.get("results"), list)):
            raise ValueError("unexpected harness output")
    except (IndexError, ValueError):
        return None, "code exited before the test harness finished"
    if len(out.get("results", [])) != len(CASES) and "fatal" not in out:
        return None, "code exited before the test harness finished"
    if "fatal" in out:
        return None, out["fatal"]
    return out["results"], None


def evaluate(task: str, data: dict | None) -> QAResult:
    """data là JSON đã qua validator; None nghĩa là đầu ra không hợp lệ sau khi đã retry."""
    if data is None:
        return _reject("output is not valid JSON for the schema after retries")
    if data.get("task") != task:
        return _reject(f"task mismatch: expected {task}, got {data.get('task')}")
    code = data.get("code", "")
    reason = check_code_safety(code)
    if reason:
        return _reject(reason)
    results, reason = run_cases(code)
    if reason:
        return _reject(reason)
    cases, failures = [], []
    for (name, value, date), res in zip(CASES, results):
        want = expected(value, date)
        ok = res["got"] == want and type(res["got"]) is type(want)
        cases.append({"name": name, "order_value": value, "order_date": date, "expected": want, "got": res["got"], "ok": ok})
        if not ok:
            failures.append(f"{name}: expected {want}, got {res['got']}")
    passed, total = len(CASES) - len(failures), len(CASES)
    if passed == total:
        return QAResult("ACCEPT", passed, total, [], "NONE", True, True, cases)
    decision: Decision = "FIX" if passed / total >= FIX_THRESHOLD else "REJECT"
    return QAResult(decision, passed, total, failures, "LOGIC", True, False, cases)


__all__ = ["QAResult", "check_code_safety", "evaluate", "run_cases"]
