import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from eval_rules import check_answer, load_cases


ROOT = Path(__file__).resolve().parent


def build_prompt(notice):
    return (
        f"通知：{notice}\n"
        "仅输出一个JSON对象，必须且只能包含time和location两个字段。"
        "已确定的信息按通知原文填写，未确定的信息使用空值null。"
        "不要解释，不要使用Markdown代码块。"
    )


def run_batch(cases, client, model, result_file, max_tokens):
    from openai import APIError

    counts = {"pass": 0, "fail": 0, "request_error": 0, "generation_incomplete": 0}
    for case in cases:
        parameters = {
            "model": model,
            "messages": [{"role": "user", "content": build_prompt(case["notice"])}],
            "extra_body": {"thinking": {"type": "disabled"}},
            "max_tokens": max_tokens,
            "stream": False,
        }
        record = {
            "case_id": case["id"],
            "created_at": datetime.now(timezone.utc).isoformat(),
            "notice": case["notice"],
            "allowed_times": case["allowed_times"],
            "allowed_locations": case["allowed_locations"],
            "request": parameters,
            "passed": None,
        }
        try:
            response = client.chat.completions.create(**parameters)
        except APIError as error:
            record.update(
                status="request_error",
                reason=type(error).__name__,
                http_status=getattr(error, "status_code", None),
            )
        else:
            record["response"] = response.model_dump(mode="json")
            choice = response.choices[0] if response.choices else None
            answer = choice.message.content if choice else None
            if choice is None or choice.finish_reason != "stop" or not isinstance(answer, str):
                record.update(
                    status="generation_incomplete",
                    reason="没有正常结束的文本回答；查看 response 复核结束原因",
                )
            else:
                passed, reason = check_answer(
                    answer, case["allowed_times"], case["allowed_locations"]
                )
                record.update(status="pass" if passed else "fail", passed=passed, reason=reason)
        result_file.write(json.dumps(record, ensure_ascii=False) + "\n")
        result_file.flush()
        counts[record["status"]] += 1
        print(f"{case['id']}: {record['status']} / {record['reason']}")
        if record.get("http_status") in {401, 402, 403}:
            print("认证、余额或访问权限错误，停止后续请求。未尝试的任务不计为回答失败。")
            break
    return counts


def main():
    parser = argparse.ArgumentParser(description="通知信息提取：真实模型调用与规则评测")
    parser.add_argument("--cases", type=Path, default=ROOT / "model_cases.json")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--model", default="deepseek-flash")
    parser.add_argument("--max-tokens", type=int, default=128)
    parser.add_argument("--yes", action="store_true", help="确认发送可能计费的真实 API 请求")
    args = parser.parse_args()
    try:
        cases = load_cases(args.cases)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if not 1 <= args.max_tokens <= 4096:
        parser.error("本练习的 max-tokens 必须在 1 到 4096 之间")
    if not args.yes:
        print(f"已检查 {len(cases)} 道任务；未调用模型。确认费用后加 --yes 执行。")
        return 0
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        parser.error("请先设置 DEEPSEEK_API_KEY 环境变量，不要把密钥写进源码")
    try:
        from openai import OpenAI
    except ImportError:
        parser.error("请先执行 python -m pip install -r requirements.txt")
    client = OpenAI(
        api_key=api_key,
        base_url="https://api.deepseek.com",
        timeout=60.0,
        max_retries=0,
    )
    run_name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid4().hex[:8]
    run_dir = args.output_dir / run_name
    run_dir.mkdir(parents=True, exist_ok=False)
    snapshot = {"cases": cases, "model": args.model, "max_tokens": args.max_tokens}
    (run_dir / "run.json").write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with (run_dir / "results.jsonl").open("x", encoding="utf-8") as result_file:
        counts = run_batch(cases, client, args.model, result_file, args.max_tokens)
    print("本批统计：", counts)
    print("结果目录：", run_dir)
    return 1 if counts["request_error"] or counts["generation_incomplete"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
