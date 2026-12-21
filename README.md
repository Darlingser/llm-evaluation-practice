# 模型结构化输出评测练习

一个小型 Python 学习项目：调用 DeepSeek 官方 API，检查模型是否按通知提取时间与地点，保存原始响应，再离线分析结果。另保留可信玩具代码的测试运行练习，以及人工模型回答评测案例。

**这是作者在 AI 指导下完成的实习准备项目；发布整理、异常处理与离线验证也使用了 AI 辅助。不是独立开发的生产级评测平台。**

## 已完成能力

- 从 JSON 任务文件读取通知和各题允许值，检查标准不直接发送给模型。
- 官方 OpenAI 兼容 SDK 接入 DeepSeek；密钥只从环境变量读取。
- 分别检查 JSON 语法、对象类型、字段、空值与题目允许值。
- 区分规则通过、规则未通过、请求失败、生成未完成。
- 每条结果写入 JSONL 并 flush；每批独立目录，避免覆盖历史运行。
- 离线分析通过情况、失败原因与接口提供的 token 用量。
- 人工预设样本验证检查器，模拟响应验证运行器，不花费 API 额度。

## 当前示例结果

`examples/model_results.json` 来自作者在整理前已实际运行的三条任务，移除了响应 ID 等非必要元数据；不是本次发布时再次调用模型得到的。

| 范围 | 结果 |
|---|---|
| 简单通知提取任务 | 3 条 |
| 原始记录中的规则检查 | 3 条通过 |
| 已记录输入 / 输出 / 总 token | 178 / 35 / 213 |

历史运行器未保存完整请求参数，不能据此保证精确重放；发布版会保存请求参数与任务快照。三条简单样本不能代表模型整体能力，100% 仅描述这份小样本。分析报告见 [示例报告](examples/model_report.md)。

## 快速开始

建议 Python 3.12；原练习环境为 WSL Python 3.12.16，SDK 为 `openai==3.57.0`。其他 Python / SDK 组合未作为本项目验证环境。

```bash
git clone https://github.com/Darlingser/llm-evaluation-practice.git
cd llm-evaluation-practice
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

如果虚拟环境提示缺少 pip，先检查 `python -m ensurepip --upgrade`；若系统缺少 venv 支持，按当前 Linux 发行版文档安装对应组件，不使用 `sudo pip`。

### 不调用 API 的演示

```bash
python verify_checker.py
python verify_pipeline.py
python analyze_results.py examples/model_results.json
python batch_eval.py
```

最后一条只检查任务配置；未加 `--yes` 不调用模型，不要求密钥。`verify_pipeline.py` 使用内存中的模拟客户端，不联网。

### 真实调用：可能计费

在 WSL / Bash 中，先安全设置当前终端的密钥：

```bash
read -r -s -p "请输入 DeepSeek API Key: " DEEPSEEK_API_KEY
printf '\n'
export DEEPSEEK_API_KEY
```

输入不显示；不要在普通命令提示符后单独执行密钥，不把密钥写进代码、提交记录或截图。然后明确确认调用：

```bash
python batch_eval.py --yes
```

默认尝试三道任务，模型 `deepseek-flash`，关闭思考，`max_tokens=128`，60 秒超时，禁用自动重试。认证、余额或访问权限错误会停止后续请求；其他 SDK 请求错误记录后继续。没有并发和自动补跑。

每批输出目录为 `results/<UTC时间>_<随机标识>/`：

- `run.json`：任务与模型配置快照。
- `results.jsonl`：每行一条任务结果，包含实际请求、完整 SDK 响应、规则和判定。

分析时复制终端打印的实际路径：

```bash
python analyze_results.py results/实际运行目录/results.jsonl --report results/实际运行目录/report.md
```

这只是读取本地结果，不再次调用模型。新生成的 `results/` 默认被 Git 忽略；发布真实业务数据前必须另外脱敏。

## 指标口径

- **规则通过率**：正常完成的文本回答中，规则通过数 /（通过数 + 未通过数）。
- **请求失败、生成未完成**：单独列出，不混入上述分母；必须连同通过率一起报告，避免隐藏故障。
- **检查器预期一致性**：程序结果与人工标签一致的数量 / 验证样本数。不是模型回答通过率。
- **token 用量**：只累加响应实际提供的数值，并显示覆盖记录数；缺失不记作 0，不直接换算成费用。

## 文件结构

```text
batch_eval.py             官方模型调用、逐条记录
eval_rules.py             纯规则检查与任务配置校验
analyze_results.py        离线报告和用量统计
model_cases.json          三道通知提取任务
validation_cases.json     检查器正反样本
verify_checker.py         验证预期标签
verify_pipeline.py        模拟故障，不调用 API
mini_eval.py              仅运行内置可信玩具代码
examples/                 脱敏历史结果、示例代码与报告
docs/                     人工评测案例、项目边界、整理说明
```

## 可信代码测试练习

先阅读 `examples/code_problems.json`，再运行：

```bash
python mini_eval.py --run-trusted
```

包含 `add` 四条测试和 `is_simple_power` 三条测试。后者只演示给定正整数样例，**不是完整的 HumanEval 兼容实现**。每条测试启动 Python 并执行断言，超时为两秒。

**subprocess、`-I`、超时和 WSL 都不是安全沙箱。禁止用此运行器执行来源不明或任意模型生成代码。** 不支持恶意代码、资源耗尽防护或通用线上判题。非零退出码不自动解释为某种异常类别。

## 限制与下一步

1. 只评固定结构化提取任务，不自动评判开放问答真实性、写作质量或推理质量。
2. 允许值使用精确比较；未列出的等价表达可能误拒绝。应先定义任务接受范围，不为迎合结果随意改标准。
3. 题目只有三条，缺少大样本、多次采样和不同任务分布，不支持排名或泛化结论。
4. 每条只记录第一个规则问题；没有线上服务、并发、自动重试和统计显著性分析。
5. 运行中断时可保留已写结果；不保证磁盘掉电持久性，也没有断点续跑。
6. 发布整理的功能不等于作者已经独立掌握。面试应区分独立完成、AI 辅助和仍需学习的部分。

下一步优先对照真实岗位与做独立迁移，而不是堆框架。项目定位与手工验证记录见 [能力边界](docs/project_scope.md)。

## 官方资料

- [DeepSeek API](https://api-docs.deepseek.com/)
- [Chat Completion 参数](https://api-docs.deepseek.com/api/create-chat-completion)
