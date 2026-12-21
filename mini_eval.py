import argparse
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description="仅供可信玩具代码使用的测试运行器，不是安全沙箱")
    parser.add_argument("--run-trusted", action="store_true", help="确认已检查内置示例代码")
    parser.add_argument("--report", type=Path, default=ROOT / "results" / "code_report.md")
    args = parser.parse_args()
    if not args.run_trusted:
        print("未执行代码。检查 examples/code_problems.json 后，加 --run-trusted 运行。")
        return
    if sys.flags.optimize:
        parser.error("本练习使用 assert 检查，不可在 Python -O / -OO 模式下运行")
    problems = json.loads((ROOT / "examples" / "code_problems.json").read_text(encoding="utf-8"))
    report = ["# 可信玩具代码检查报告", "", "只检查内置测试，不代表完整正确性；超时不是沙箱。", ""]
    for problem in problems:
        passed_count = 0
        timeout_count = 0
        for test in problem["tests"]:
            program = problem["solution"] + "\n" + test
            try:
                result = subprocess.run(
                    [sys.executable, "-I", "-c", program],
                    capture_output=True,
                    text=True,
                    timeout=2,
                )
            except subprocess.TimeoutExpired:
                timeout_count += 1
                report.extend([f"## {problem['id']} / 超时", "", test, ""])
            else:
                if result.returncode == 0:
                    passed_count += 1
                else:
                    report.extend([
                        f"## {problem['id']} / 非零退出码 {result.returncode}", "",
                        test, "", "```text", result.stderr, "```", "",
                    ])
        line = f"- {problem['id']}: {passed_count}/{len(problem['tests'])}，超时 {timeout_count} 条"
        report.append(line)
        print(line)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text("\n".join(report) + "\n", encoding="utf-8")
    print("报告：", args.report)


if __name__ == "__main__":
    main()
