import io
import json
from types import SimpleNamespace

import httpx2 as httpx
from openai import APIConnectionError, AuthenticationError

from analyze_results import build_report
from batch_eval import run_batch


class FakeResponse:
    def __init__(self, content, finish_reason="stop"):
        self.choices = [SimpleNamespace(
            message=SimpleNamespace(content=content), finish_reason=finish_reason,
        )]

    def model_dump(self, mode):
        choice = self.choices[0]
        return {
            "model": "offline-fake-model",
            "choices": [{
                "message": {"content": choice.message.content},
                "finish_reason": choice.finish_reason,
            }],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        }


class FakeClient:
    def __init__(self, outcomes):
        self.outcomes = iter(outcomes)
        self.calls = 0
        self.chat = SimpleNamespace(completions=self)

    def create(self, **parameters):
        self.calls += 1
        outcome = next(self.outcomes)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class ObservedBuffer(io.StringIO):
    def __init__(self):
        super().__init__()
        self.flush_count = 0

    def flush(self):
        self.flush_count += 1
        super().flush()


def make_cases(count):
    return [{
        "id": f"offline_{index}",
        "notice": "时间未定，地点为302教室。",
        "allowed_times": [None],
        "allowed_locations": ["302教室"],
    } for index in range(count)]


def main():
    request = httpx.Request("POST", "https://api.deepseek.com/chat/completions")
    connection_error = APIConnectionError(request=request)
    client = FakeClient([
        FakeResponse('{"time":null,"location":"302教室"}'),
        FakeResponse('{"time":null,"location":"303教室"}'),
        FakeResponse('{"time":', "length"),
        connection_error,
        FakeResponse('{"time":null,"location":"302教室"}'),
    ])
    output = ObservedBuffer()
    counts = run_batch(make_cases(5), client, "offline-fake-model", output, 128)
    expected = {"pass": 2, "fail": 1, "request_error": 1, "generation_incomplete": 1}
    if counts != expected or output.flush_count != 5 or len(output.getvalue().splitlines()) != 5:
        raise RuntimeError("状态分类、逐条保存或失败后继续验证不通过")
    records = [json.loads(line) for line in output.getvalue().splitlines()]
    report = build_report(records)
    if "66.7%" not in report or "total_tokens：已知合计 60" not in report:
        raise RuntimeError("离线统计的分母或 token 统计验证不通过")
    denied = AuthenticationError(
        "offline authentication failure",
        response=httpx.Response(401, request=request),
        body=None,
    )
    denied_client = FakeClient([denied])
    output = ObservedBuffer()
    run_batch(make_cases(3), denied_client, "offline-fake-model", output, 128)
    if denied_client.calls != 1 or len(output.getvalue().splitlines()) != 1:
        raise RuntimeError("认证失败后停止验证不通过")
    interrupted_client = FakeClient([
        FakeResponse('{"time":null,"location":"302教室"}'),
        RuntimeError("offline interruption"),
    ])
    output = ObservedBuffer()
    try:
        run_batch(make_cases(2), interrupted_client, "offline-fake-model", output, 128)
    except RuntimeError:
        if output.flush_count != 1 or len(output.getvalue().splitlines()) != 1:
            raise RuntimeError("中断前结果保存验证不通过")
    else:
        raise RuntimeError("未预期错误不应被当成 API 错误吞掉")
    print("流水线离线验证通过：状态分类、逐条保存、故障后继续、401停止、中断保留与离线统计")


if __name__ == "__main__":
    main()
