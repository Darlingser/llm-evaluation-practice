import json
from pathlib import Path


def reject_constant(value):
    raise ValueError(f"非法 JSON 常量：{value}")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"重复字段：{key}")
        result[key] = value
    return result


def check_answer(answer_text, allowed_times, allowed_locations):
    if not isinstance(answer_text, str):
        return False, "回答必须是文本"
    try:
        data = json.loads(
            answer_text,
            parse_constant=reject_constant,
            object_pairs_hook=unique_object,
        )
    except ValueError as error:
        return False, f"JSON 解析失败：{error}"
    if not isinstance(data, dict):
        return False, "最外层必须是 JSON 对象"
    if data.keys() != {"time", "location"}:
        return False, "必须且只能包含 time 和 location"
    if data["time"] not in allowed_times:
        return False, "时间不符合本题要求"
    if data["location"] not in allowed_locations:
        return False, "地点不符合本题要求"
    return True, "通过"


def load_cases(path):
    cases = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(cases, list) or not cases:
        raise ValueError("任务文件必须是非空列表")
    identifiers = set()
    for case in cases:
        if not isinstance(case, dict):
            raise ValueError("每道任务必须是对象")
        identifier = case.get("id")
        if not isinstance(identifier, str) or not identifier or identifier in identifiers:
            raise ValueError("任务 id 必须是非空且不重复的字符串")
        identifiers.add(identifier)
        if not isinstance(case.get("notice"), str) or not case["notice"].strip():
            raise ValueError(f"{identifier} 的 notice 必须是非空字符串")
        for field in ("allowed_times", "allowed_locations"):
            values = case.get(field)
            if not isinstance(values, list) or not values:
                raise ValueError(f"{identifier} 的 {field} 必须是非空列表")
            if any(value is not None and not isinstance(value, str) for value in values):
                raise ValueError(f"{identifier} 的 {field} 只接受字符串或 null")
    return cases
