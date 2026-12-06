Paired tasks: **272** of 273 (excluded: task 259).

| Harness | Mean score [95% CI] | R0.8 [CI] | R1 [CI] | Cost/task geo CRIS | Cost/task global | Time/task | Requests/task |
|---|---|---|---|---|---|---|---|
| pi | 0.671 [0.630, 0.711] | 0.526 [0.467, 0.585] | 0.305 [0.250, 0.360] | $0.267 | $0.243 | 72 s | 7.2 |
| dsh | 0.643 [0.600, 0.684] | 0.496 [0.438, 0.555] | 0.287 [0.232, 0.342] | $0.352 | $0.320 | 90 s | 9.0 |
| deepagents | 0.674 [0.633, 0.716] | 0.537 [0.478, 0.596] | 0.349 [0.294, 0.404] | $0.326 | $0.297 | 90 s | 7.8 |

**Pairwise (score difference a − b, paired over tasks)**

| a − b | diff | 95% CI | permutation p | Holm p | wins a / b / ties | sign-test p |
|---|---|---|---|---|---|---|
| pi − dsh | +0.028 | [-0.006, +0.063] | 0.126 | 0.253 | 52 / 43 / 177 | 0.412 |
| pi − deepagents | -0.003 | [-0.039, +0.032] | 0.859 | 0.859 | 50 / 53 / 169 | 0.844 |
| dsh − deepagents | -0.031 | [-0.063, +0.002] | 0.061 | 0.182 | 36 / 50 / 186 | 0.161 |

**Per family (mean score [95% CI])**

| Family | n | pi | dsh | deepagents |
|---|---|---|---|---|
| Business Operations | 71 | 0.738 [0.669, 0.801] | 0.708 [0.635, 0.778] | 0.698 [0.620, 0.771] |
| Content Production | 14 | 0.785 [0.617, 0.928] | 0.746 [0.568, 0.888] | 0.739 [0.542, 0.906] |
| Research and Analysis | 40 | 0.680 [0.575, 0.782] | 0.666 [0.557, 0.762] | 0.679 [0.574, 0.780] |
| Software Engineering | 81 | 0.547 [0.469, 0.623] | 0.493 [0.413, 0.574] | 0.546 [0.471, 0.627] |
| Systems Engineering | 65 | 0.732 [0.649, 0.815] | 0.722 [0.633, 0.801] | 0.800 [0.727, 0.872] |
| Web Development | 1 | 0.000 [0.000, 0.000] | 0.800 [0.800, 0.800] | 0.000 [0.000, 0.000] |

**Outcomes (final counted trial per task; all 273 tasks)**

| Harness | pass | wrong answer | ceiling | ceiling but passing | agent_error | infra (final) | infra attempts | turn-limit hits | timeouts | safety-gate failures |
|---|---|---|---|---|---|---|---|---|---|---|
| pi | 83 | 189 | 0 | 0 | 0 | 1 | 3 | 0 | 0 | 11 |
| dsh | 78 | 194 | 0 | 0 | 0 | 1 | 3 | 0 | 0 | 15 |
| deepagents | 95 | 177 | 0 | 0 | 0 | 1 | 3 | 0 | 0 | 11 |

**Failure categories (paired tasks with score < 1)**

- pi: completed_partial 163, completed_zero 26
- dsh: completed_partial 166, completed_zero 28
- deepagents: completed_partial 154, completed_zero 23

**Tokens per task (all counted attempts incl. infra; raw, from provider trace)**

| Harness | input (uncached) | cache read | cache write | output | total cost geo CRIS | total cost global |
|---|---|---|---|---|---|---|
| pi | 17 | 75,562 | 15,347 | 7,563 | $73.03 | $66.39 |
| dsh | 22 | 156,683 | 19,389 | 9,562 | $95.98 | $87.25 |
| deepagents | 18 | 108,545 | 17,644 | 9,337 | $89.11 | $81.01 |

Gateway cross-check (every Bedrock call incl. smoke, pilot, gates, retries, old-hook trials and semantic-judge calls): 7107 calls, $271.77 geo CRIS / $247.06 global; non-200: {'500:NoCredentialsError': 1, '499:BrokenPipeError': 10}.

**Hook / controller check for the 8 root-controller tasks (counted trial)**

| Task | pi | dsh | deepagents |
|---|---|---|---|
| task 262 | full-pi-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 | full-dsh-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 | full-deepagents-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 |
| task 263 | full-pi-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.0 | full-dsh-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.0 | full-deepagents-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.0 |
| task 264 | full-pi-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.4 | full-dsh-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.4 | full-deepagents-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.4 |
| task 265 | full-pi-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.0 | full-dsh-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.0 | full-deepagents-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.0 |
| task 269 | full-pi-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 | full-dsh-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 | full-deepagents-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 |
| task 270 | full-pi-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 | full-dsh-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 | full-deepagents-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 |
| task 271 | full-pi-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.4 | full-dsh-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.4 | full-deepagents-rootctl, uid 0, hooks original (abf04e5e70a6), score 0.4 |
| task 274 | full-pi-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 | full-dsh-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 | full-deepagents-rootctl, uid 0, hooks original (abf04e5e70a6), score 1.0 |

Dropped rows on these 8 (old controller or patched hooks): 28 (full-deepagents, full-dsh, full-pi, full-pi-retry1).
