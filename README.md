<div align="center">

# harness-eval

**模型不变，只换外壳：三个开源 agent harness 的科学对比**

中文 · [English](README.en.md)

![model](https://img.shields.io/badge/model-Claude%20Opus%205.5%20on%20Bedrock-7c3aed)
![benchmarks](https://img.shields.io/badge/benchmarks-Terminal--Bench%202.0%20%C2%B7%20Harness--Bench-0ea5e9)
![trials](https://img.shields.io/badge/trials-1%2C278-22c55e)
![spend](https://img.shields.io/badge/model%20spend-%24367-f59e0b)

[📊 评测报告](https://liucao.me/agent/harness-eval/) · [🔍 Terminal-Bench 2.0 逐题报告](https://liucao.me/agent/harness-eval/tb2/) · [🧰 评测 skill](skill/harness-eval/)

</div>

---

## 一句话结论

> 同一个模型（Claude Opus 5.5）、同样的题目，**pi、dsh、deepagents 三个 harness 的分数分不出高低**；
> 但 **pi 在两套考试里都最便宜、最快**：比另外两个省约 40%（Terminal-Bench 2.0）和约 20%（Harness-Bench）。

## harness 是什么，为什么要比

- **一个 agent = 模型 + harness。** 模型负责思考；harness 是包在模型外面的程序，负责给工具、跑循环、处理细节，让模型能真正读文件、运行命令、改代码。
- 大家比较的往往是模型。但同一个模型换一个 harness，成绩也可能改变；改变多少，公开研究的答案并不一致。
- 所以这里只换 harness，其余全部固定，用两套出发点不同的考试互相验证。

## 结果

**Terminal-Bench 2.0**：77 道终端题 × 每题 2 次，测试脚本判对错

| harness | 通过率 | 每次费用 | 每次用时 |
|---|---|---|---|
| 🟣 pi 1.8.0 | **81.8%** | **$0.138** | **2.9 分钟** |
| 🔵 deepagents 0.7.44 | 81.2% | $0.225 | 4.9 分钟 |
| 🟢 dsh 0.2.2-rc.5 | 78.6% | $0.246 | 3.7 分钟 |

**Harness-Bench**：272 道工作流题 × 每题 1 次，分项给分 + 安全关（0–1 分）

| harness | 平均分 | 每次费用 | 每次用时 |
|---|---|---|---|
| 🔵 deepagents 0.7.44 | **0.674** | $0.326 | 1.5 分钟 |
| 🟣 pi 1.8.0 | 0.671 | **$0.267** | **1.2 分钟** |
| 🟢 dsh 0.2.2-rc.5 | 0.643 | $0.352 | 1.5 分钟 |

两套考试里，所有两两差值的 95% 置信区间都跨过 0（配对 bootstrap + 置换检验）。完整的表格、失败类型和局限，见[评测报告](https://liucao.me/agent/harness-eval/)。

## 推荐哪一个，适合什么场景

**推荐 pi**（在这个模型和这两类题目上）：分数和另外两个分不出高低，但最便宜、最快；只有 4 个工具，结构最简单；自带 Bedrock 支持。

| harness | 适合的场景 |
|---|---|
| 🟣 pi | 批量的自动任务：不需要人盯着、要反复运行的任务，例如定时整理数据、批量修改文件、在脚本里调用 agent 完成一步 |
| 🔵 deepagents | 演示和示例代码：基于 LangChain 的 Python 库，能直接嵌进自己的程序；自带「先列计划、再分给子 agent」的流程 |
| 🟢 dsh | 改进 harness 本身：所有部件都是插件，连主循环都能替换，适合一次换一个部件做对比研究 |

**不适合的情况**

- 不建议用它们替换已经在用的成熟 harness（例如 Claude Code）来做日常开发：这次评测没有证据表明它们做得更好。
- pi 在设计上没有沙箱，这次评测里三者也都没有在真正的沙箱里运行。请放在单独的机器或容器里运行，不要在存有个人配置和凭证的机器上运行。

## 怎么测才公平

```mermaid
flowchart LR
  A[选评测框架] --> B[参考答案验证题目]
  B --> C[写 PLAN.md 并固定]
  C --> D[试跑]
  D --> E[全量运行]
  E --> F[逐次记账 ledger]
  F --> G[配对统计]
  G --> H[出表和报告]
```

- **先验证题目**：官方参考答案在本机都过不了的题，剔除。
- **先写计划再开跑**：题目、重复次数、预算、剔除规则都提前写进 `PLAN.md`；中途改动记成带日期的 Decision。
- **失败分类**：正常做完、超时、agent 出错、环境故障。环境故障重跑，不计分；超时也照样判分。
- **统一口径**：同一个模型 ID（每次核对），同一张价格表，token 拆成输入、输出、写缓存、读缓存再算钱。
- **只读记录做分析**：分析脚本只读运行记录，不手工改数。

## 仓库结构

| 目录 | 内容 |
|---|---|
| [`tb2/`](tb2/) | Harbor + Terminal-Bench 2.0：三个 harness 的适配器、工具链、计划、结果（[RESULTS.md](tb2/x86/RESULTS.md)） |
| [`hb/`](hb/) | Harness-Bench：Bedrock 网关、评测机脚本、计划、结果（[RESULTS.md](hb/x86/RESULTS.md)） |
| [`page/`](page/) | 评测报告页面的生成器：`make.py`（主页）、`reports.py`（逐题报告） |
| [`skill/harness-eval/`](skill/harness-eval/) | 可复用的评测 skill：步骤、选框架、计划模板、记录格式、`analyze.py` |
| [`lab/`](lab/) | 三个 harness 的安装方法，以及怎么接到 Bedrock |
| [`bench/`](bench/) | 最早的小型对比：一个埋了 3 个 bug 的小项目 |
| [`tools/`](tools/) | 只用 SSM 的评测机工具：`rx.sh` 运行命令，`xpush.py` / `xpull.py` 传文件 |
| [`REQUIREMENTS.md`](REQUIREMENTS.md) | 需求清单和完成状态 |

## 复现

1. 准备一台 x86 机器（本次是 m8i.8xlarge，1 TB 磁盘），装 Docker，给它一个能调用 Bedrock 的实例角色。
2. 按 [`lab/README.md`](lab/README.md) 装好三个 harness。
3. Terminal-Bench 2.0：按 [`tb2/x86/PLAN.md`](tb2/x86/PLAN.md) 先跑参考答案，再跑试跑和全量；用 `tb2/x86/analyze.py` 分析。
4. Harness-Bench：按 [`hb/x86/PLAN.md`](hb/x86/PLAN.md) 和 [`hb/x86/patch/README.md`](hb/x86/patch/README.md) 接入三个 harness；用 `hb/x86/analyze.py` 分析。
5. 生成页面：见 [`page/README.md`](page/README.md)。

## 安全和版权

- **只走 SSM**：不开 22 端口，不用 SSH（包括 SSH over SSM）；评测机的安全组入站全关。
- **不保存凭证**：生成公开页面前，逐条清理账号 ID、ARN、资源 ID、内网地址、路径、邮箱和密钥，并用 gitleaks 复查。
- **Harness-Bench 没有许可证**：本仓库不复制它的代码和题目，只用文字说明我们改了什么；公开页面只放它的汇总数字。

## 参考

- arXiv 2609.11987：模型自家 harness 和中立 harness 的对比，以及评测方法和统计口径问题
- [Harness-Bench](https://github.com/Qihoo360/harness-bench)（arXiv 2605.27922）
- [Terminal-Bench 2.0](https://github.com/harbor-framework/terminal-bench-2)
- [HAL](https://github.com/princeton-pli/hal-harness) · [Inspect AI](https://github.com/UKGovernmentBEIS/inspect_ai)
