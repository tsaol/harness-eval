# pi vs dsh vs deepagents: one bug-fix task, 2 runs each

Date: 2026-12-05 (UTC+8). All runs used Amazon Bedrock, Claude Opus 5.5 (`jp.anthropic.claude-opus-5-5`, ap-northeast-1).

## Setup

- **Task repo** (`template/`, a git repo): `shopkit`, a small order-pricing library. It has 8 modules (catalog, inventory, discounts, money, orders, pricing, report, `__init__`), 7 test files, a README and `docs/design.md`. That is 392 lines of Python in total. `report.py` and the README are distractors that pricing doesn't use.
- **Planted bugs** (3, independent). With the bugs, 8 of 22 tests fail; with `reference.patch` (4 changed lines), all 22 pass.
  1. `money.round_money` rounds down instead of half-up.
  2. `discounts.bulk_percent` uses `>` instead of `>=` (off by one at 10 and 50 units).
  3. `Order.__init__(lines=[])` has a mutable default. This one also leaks lines between tests, so 4 pricing tests fail for two reasons at once.
- **Same prompt for every run:** "The tests in this repo fail. Find and fix the bugs in the source code so that `python -m pytest -q` passes. Do not modify any file under tests/. When done, run the tests and report the result."
- **Same Python:** `bench/venv` (Python 3.12 + pytest) is first on PATH for every harness.
- **Modes and timeout:** non-interactive, each run in a fresh copy of the template (`runs/<harness>-<n>/repo`), 15-min timeout:
  - pi 1.8.0: `pi -p`
  - dsh 0.2.2-rc.5: `dsh headless --patch bedrock.patch.yml`
  - deepagents 0.7.44: `run.py`, with `LocalShellBackend` and default tools
- **Runs:** round 1 ran the three harnesses in parallel, then round 2 did the same.
- **Measurement:**
  - Pass means I ran `pytest` myself after the harness finished and `git diff -- tests/` was empty.
  - Usage comes from each harness's own record:
    - pi: the session `.jsonl`
    - dsh: `session.v4.jsonl.zstd`
    - deepagents: a LangChain callback on every model call, added to `run.py` behind `RUN_LOG` (off by default)
  - Raw logs are in `runs/*/logs/`. `analyze.py` produces `results.json`.
- **Price assumption:** $4/M input, $20/M output, cache write 1.25× input ($5/M), cache read 0.1× input ($0.40/M). The cache multipliers are the usual Anthropic ones; I did not check them against the Bedrock price page.

## Runs

| run | pass | wall s | model calls | tool calls | prompt tokens (uncached + cache write + cache read) | output tokens | $ | tests before first edit | diff |
|---|---|---|---|---|---|---|---|---|---|
| pi-1 | yes | 14.3 | 4 | bash ×3 | 10 + 8,906 + 14,864 | 1,023 | 0.071 | yes | +4/−4 |
| pi-2 | yes | 16.1 | 4 | bash ×3 | 10 + 8,473 + 13,791 | 1,183 | 0.072 | yes | +4/−4 |
| dsh-1 | yes | 11.9 | 4 (+1 title call) | bash ×3 | 10 + 14,419 + 31,786 | 1,069 | 0.106 | yes | +4/−4 |
| dsh-2 | yes | 12.7 | 4 (+1 title call) | bash ×3 | 10 + 6,670 + 39,990 | 1,156 | 0.073 | yes | +4/−4 |
| deepagents-1 | yes | 11.3 | 4 | execute ×3 | 10 + 6,352 + 24,283 | 1,110 | 0.064 | yes | +4/−4 |
| deepagents-2 | yes | 12.0 | 4 | execute ×3 | 10 + 7,538 + 25,636 | 1,113 | 0.070 | yes | +4/−4 |

## Averages per harness

| harness | pass | wall s | prompt tokens / run | output tokens | $ / run | first-call prompt | tools offered |
|---|---|---|---|---|---|---|---|
| pi | 2/2 | 15.2 | 23,027 | 1,103 | 0.071 | 2,334 | 4 (read, bash, edit, write) |
| dsh | 2/2 | 12.3 | 46,442 | 1,112 | 0.089 (+ untracked title call) | 8,388 | 23 (bash, read, edit, write, glob, grep, todo_write, subagent, workflow, goals, jobs, skill, web_fetch, …) |
| deepagents | 2/2 | 11.7 | 31,914 | 1,112 | 0.067 | 4,384 | 9 (ls, read_file, write_file, edit_file, delete, glob, grep, execute, task) |

Total spend for the 6 runs: about **$0.46**.

## What differed (only what the logs show)

1. **The model, not the harness, decided the strategy, and it was the same every time.** All 6 runs did exactly 4 model calls and 3 shell calls in the same order:
   - run the tests and list files;
   - `cat` all sources plus the failing test files in one call (3 runs also read `docs/design.md`);
   - fix all three bugs in one Python heredoc, then re-run the tests.
   No run used the harness's own read/edit tools, a todo list or a subagent. pi's system prompt says "Use read to examine files instead of cat", and the model used `cat` anyway. On a task this small, the shared form the paper describes (a commoditised loop, §5.1) is what you see: the three loops behave the same.
2. **The fixed cost per call differs about 3×, and it comes from what each harness puts in the prompt.** The first call carried about 2.3k tokens in pi, 4.4k in deepagents and 8.4k in dsh. dsh describes 23 tools; pi describes 4. This matches the paper's positions: pi is minimal, deepagents ships many built-in features, dsh treats everything as a plugin. Over 4 calls, dsh sent about twice pi's prompt tokens. Prompt caching hid most of the price difference (dsh run 2 cost about the same as pi), so the gap shows up in tokens more than in dollars.
3. **The task-level cost was nearly the same.** Output was about 1.1k tokens in every run. Costs were $0.064–0.106 per run; the spread inside dsh (run 1 wrote more cache) is as big as the spread between harnesses.
4. **The session records differ in how detailed they are, as the paper says (§5.1 element 2).**
   - dsh wrote an event log of about 40 events per run: step start/end, tool call, job registered/settled, permission preset, sandbox mode, approval policy, request header with all tool schemas. It also made an extra model call to title the session, which its log does not price.
   - pi wrote a 12-entry tree of linked entries (`id`/`parentId`), with its own cost estimate per call.
   - deepagents persisted nothing by default. Every usage number here comes from a callback I added.
5. **The defaults differ in ways that matter (quirks and settings live in config).**
   - pi set `thinkingLevel: medium` on its own, and its model calls were about 30–40% slower (1.8–6.1 s vs 1.3–4.8 s for dsh). That is most of its extra wall time; startup is only 0.2–0.5 s for all three.
   - dsh ran with preset `workspace-write` and approval policy `ask`, which headless mode auto-approved here.
   - deepagents has no todo tool in its default set, which fits the paper's note that PR #4929 removed planning from the default stack.

## What is unfair or limited

- One small task (392 lines) and only 2 runs per harness. The model read everything in one `cat`, so the planted distractors and "reading strategy" never mattered. A larger repo would be needed to see progressive disclosure or subagents pay off.
- Reasoning settings were not equal: pi explicitly sets medium thinking. dsh and deepagents used their defaults; the deepagents output also contained reasoning blocks.
- deepagents ran through my small `run.py` (default `create_deep_agent`, `LocalShellBackend`), not a product CLI. Its tools and prompt are the library defaults.
- dsh's extra title call is not counted in tokens or $.
- None of the harnesses ran in a real sandbox: all commands ran as a normal user on a shared dev machine.
- The cache prices are assumed (see Setup).
