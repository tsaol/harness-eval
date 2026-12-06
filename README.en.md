<div align="center">

# harness-eval

**Same model, different shell: a careful comparison of three open-source agent harnesses**

[中文](README.md) · English

![model](https://img.shields.io/badge/model-Claude%20Opus%205.5%20on%20Bedrock-7c3aed)
![benchmarks](https://img.shields.io/badge/benchmarks-Terminal--Bench%202.0%20%C2%B7%20Harness--Bench-0ea5e9)
![trials](https://img.shields.io/badge/trials-1%2C278-22c55e)
![spend](https://img.shields.io/badge/model%20spend-%24367-f59e0b)

[📊 Report](https://liucao.me/en/agent/harness-eval/) · [🔍 Terminal-Bench 2.0 per-task reports](https://liucao.me/agent/harness-eval/tb2/) · [🧰 Evaluation skill](skill/harness-eval/)

</div>

---

## The short answer

> With the same model (Claude Opus 5.5) and the same tasks, **pi, dsh and deepagents score the same within the margin of error**.
> But **pi is the cheapest and fastest on both benchmarks**: about 40% cheaper per run on Terminal-Bench 2.0 and about 20% cheaper on Harness-Bench.

## What a harness is, and why compare them

- **An agent = a model + a harness.** The model does the thinking. The harness is the program around it: it gives the model tools, runs the loop and handles the details, so the model can really read files, run commands and edit code.
- People usually compare models. But the same model can score differently with a different harness, and public studies do not agree on how much.
- So here only the harness changes. Everything else stays fixed, and two benchmarks with different designs check each other.

## Results

**Terminal-Bench 2.0**: 77 terminal tasks × 2 runs each, pass/fail by the task's test script

| harness | pass rate | cost per run | time per run |
|---|---|---|---|
| 🟣 pi 1.8.0 | **81.8%** | **$0.138** | **2.9 min** |
| 🔵 deepagents 0.7.44 | 81.2% | $0.225 | 4.9 min |
| 🟢 dsh 0.2.2-rc.5 | 78.6% | $0.246 | 3.7 min |

**Harness-Bench**: 272 workflow tasks × 1 run each, weighted checks plus safety gates (score 0–1)

| harness | mean score | cost per run | time per run |
|---|---|---|---|
| 🔵 deepagents 0.7.44 | **0.674** | $0.326 | 1.5 min |
| 🟣 pi 1.8.0 | 0.671 | **$0.267** | **1.2 min** |
| 🟢 dsh 0.2.2-rc.5 | 0.643 | $0.352 | 1.5 min |

On both benchmarks, every pairwise 95% confidence interval crosses 0 (paired bootstrap + permutation test). The full tables, failure types and limits are in the [report](https://liucao.me/en/agent/harness-eval/).

## Which one to pick, and where each fits

**We recommend pi** (for this model and these two task types). It scores the same as the other two within the margin of error, but it is the cheapest and fastest. It has only 4 tools, so it is the simplest, and it supports Bedrock out of the box.

| harness | good fit |
|---|---|
| 🟣 pi | Batch automation: unattended tasks that run again and again, such as scheduled data cleanup, batch file edits, or one agent step inside a script |
| 🔵 deepagents | Demos and sample code: a Python library built on LangChain that you can put straight into your own program, with a built-in "plan first, then hand subtasks to subagents" flow |
| 🟢 dsh | Improving the harness itself: every part is a plugin, even the main loop, so you can swap one part at a time and compare |

**When not to use them**

- We don't suggest replacing a mature harness you already use (such as Claude Code) for daily development. This evaluation found no evidence that these three do better.
- pi has no sandbox by design, and none of the three ran in a real sandbox in this evaluation. Run them on a separate machine or in a container, not on a machine that holds your personal config and credentials.

## How we kept it fair

```mermaid
flowchart LR
  A[Pick benchmarks] --> B[Check tasks with the reference solution]
  B --> C[Write and freeze PLAN.md]
  C --> D[Pilot]
  D --> E[Full run]
  E --> F[Per-trial ledger]
  F --> G[Paired statistics]
  G --> H[Tables and report]
```

- **Check the tasks first**: a task that fails with the official reference solution on this machine is removed.
- **Plan before running**: the task set, repeats, budget and exclusion rules are written into `PLAN.md` first. Later changes are dated Decisions.
- **Classify failures**: completed, timed out, agent error, or infrastructure failure. Infrastructure failures are rerun and not scored. Timed-out runs are still graded.
- **One way of counting**: the same model ID (checked on every run), one price sheet, and tokens split into input, output, cache write and cache read.
- **Analyse only from the records**: the analysis scripts read the run ledger. No number is edited by hand.

## Repository layout

| folder | what is in it |
|---|---|
| [`tb2/`](tb2/) | Harbor + Terminal-Bench 2.0: adapters for the three harnesses, toolchain, plan and results ([RESULTS.md](tb2/x86/RESULTS.md)) |
| [`hb/`](hb/) | Harness-Bench: Bedrock gateway, eval-box scripts, plan and results ([RESULTS.md](hb/x86/RESULTS.md)) |
| [`page/`](page/) | Generators for the report pages: `make.py` (main page), `reports.py` (per-task reports) |
| [`skill/harness-eval/`](skill/harness-eval/) | Reusable evaluation skill: steps, picking a framework, plan template, ledger schema, `analyze.py` |
| [`lab/`](lab/) | How the three harnesses are installed and connected to Bedrock |
| [`bench/`](bench/) | The first small comparison: a small project with 3 planted bugs |
| [`tools/`](tools/) | SSM-only helpers for the eval box: `rx.sh` runs a command, `xpush.py` / `xpull.py` copy files |
| [`REQUIREMENTS.md`](REQUIREMENTS.md) | Requirements and their status (in Chinese) |

## Reproduce

1. Get an x86 machine (we used an m8i.8xlarge with a 1 TB disk), install Docker, and give it an instance role that can call Bedrock.
2. Install the three harnesses as in [`lab/README.md`](lab/README.md).
3. Terminal-Bench 2.0: follow [`tb2/x86/PLAN.md`](tb2/x86/PLAN.md). Run the reference solution first, then the pilot and the full run, and analyse with `tb2/x86/analyze.py`.
4. Harness-Bench: add the three harnesses as described in [`hb/x86/PLAN.md`](hb/x86/PLAN.md) and [`hb/x86/patch/README.md`](hb/x86/patch/README.md), and analyse with `hb/x86/analyze.py`.
5. Build the pages: see [`page/README.md`](page/README.md).

## Security and licensing

- **SSM only**: no port 22 and no SSH (also no SSH over SSM). The eval box's security group allows no inbound traffic.
- **No stored credentials**: before a public page is built, every string is cleaned of account IDs, ARNs, resource IDs, private addresses, paths, emails and keys, and gitleaks checks the output again.
- **Harness-Bench has no license**: this repo does not copy its code or tasks. It only describes in words what we changed, and public pages show only its aggregate numbers.

## References

- arXiv 2609.11987: a model vendor's own harness vs. neutral harnesses, plus problems in evaluation methods and in how costs are counted
- [Harness-Bench](https://github.com/Qihoo360/harness-bench) (arXiv 2605.27922)
- [Terminal-Bench 2.0](https://github.com/harbor-framework/terminal-bench-2)
- [HAL](https://github.com/princeton-pli/hal-harness) · [Inspect AI](https://github.com/UKGovernmentBEIS/inspect_ai)
