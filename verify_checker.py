import json
from pathlib import Path

from eval_rules import check_answer


def main():
    path = Path(__file__).resolve().parent / "validation_cases.json"
    samples = json.loads(path.read_text(encoding="utf-8"))
    matched = 0
    for sample in samples:
        actual, reason = check_answer(
            sample["answer"], sample["allowed_times"], sample["allowed_locations"]
        )
        agrees = actual is sample["expected_pass"]
        matched += agrees
        print(f"{sample['id']}: {'一致' if agrees else '不一致'} / {reason}")
    print(f"人工预期与程序判定一致：{matched}/{len(samples)}")
    return 0 if matched == len(samples) else 1


if __name__ == "__main__":
    raise SystemExit(main())
