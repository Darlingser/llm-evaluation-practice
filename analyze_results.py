import argparse
import json
from collections import Counter
from pathlib import Path


def read_records(path):
    text = path.read_text(encoding="utf-8")
    records = json.loads(text) if path.suffix == ".json" else [
        json.loads(line) for line in text.splitlines() if line.strip()
    ]
    if not isinstance(records, list) or any(not isinstance(record, dict) for record in records):
        raise ValueError("结果必须是对象列表或每行一个对象的 JSONL")
    for record in records:
        if record.get("status") not in {"pass", "fail", "request_error", "generation_incomplete"}:
            raise ValueError("结果包含缺失或未知的 status")
    return records


def build_report(records):
    counts = Counter(record["status"] for record in records)
    evaluated = counts["pass"] + counts["fail"]
    rate = f"{counts['pass'] / evaluated:.1%}" if evaluated else "无可判定回答"
    lines = [
        "# 模型结构化输出评测报告", "",
        f"- 已保存任务结果：{len(records)}",
        f"- 规则通过：{counts['pass']}",
        f"- 规则未通过：{counts['fail']}",
        f"- 请求失败：{counts['request_error']}",
        f"- 生成未正常完成：{counts['generation_incomplete']}",
        f"- 正常完成文本回答的规则通过率：{rate}", "",
        "请求失败与生成未完成单独列出，不混入上述通过率分母。",
        "请同时报告全部状态；该比例不是完整任务成功率，也不是模型整体能力。", "",
        "## Token 用量", "",
    ]
    usage_records = [record.get("response", {}).get("usage") for record in records]
    for field in ("prompt_tokens", "completion_tokens", "total_tokens"):
        values = [usage[field] for usage in usage_records if isinstance(usage, dict)
                  and isinstance(usage.get(field), int) and not isinstance(usage[field], bool)]
        lines.append(f"- {field}：已知合计 {sum(values)}；提供该字段的记录 {len(values)}/{len(records)}")
    lines.extend(["", "缺失用量不视为 0；token 数不等于费用金额。", "", "## 逐条结果", ""])
    for record in records:
        lines.append(f"### {record.get('case_id', '未提供编号')} / {record['status']}")
        lines.extend(["", f"原因：{record.get('reason', '')}", "", "原始内容（JSON 字符串表示）：", ""])
        choices = record.get("response", {}).get("choices") or []
        answer = choices[0].get("message", {}).get("content") if choices else None
        lines.extend(["```json", json.dumps(answer, ensure_ascii=False), "```", ""])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="本地分析已有 JSON / JSONL 结果，不调用模型")
    parser.add_argument("results", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        report = build_report(read_records(args.results))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(report)
    if args.report:
        args.report.write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
