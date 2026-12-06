# page

Source of liucao.me/agent/harness-eval/.

1. `python3 fill.py tb2 <tb2>/summary.json --ledger <tb2>/ledger.jsonl --analysis <tb2>/analysis.json`
   and `python3 fill.py hb <hb>/summary.json` copy the numbers into `data.json` (failure counts come from the ledger).
2. `python3 make.py` writes the Chinese page into the liucao.me checkout. `python3 test_make.py` checks the build with fake data.
3. In liucao.me, run `tools/i18n/build.py` (venv with bs4 + boto3) for the English copy and the language switch.
   It rewrites cache.json and other pages: keep only this page's files and append new cache keys to HEAD's cache.json.

## Per-trial reports (tb2/ subpages; Harness-Bench is aggregate-only: its repo has no license)

4. On the eval box (as the normal user): `python3 box_extract.py ~/slim/out` writes slim dumps `tb2.jsonl.gz` and `hb.jsonl.gz`
   (prompt, trajectory steps, verifier / grader output; long strings cut to head + tail). Copy it there with `tools/xpush.py`
   and pull the two files back with `tools/xpull.py` (SSM only).
5. `python3 reports.py --data <dir with the two dumps>` writes `agent/harness-eval/tb2/` into the liucao.me checkout (`--hb-local` also writes Harness-Bench pages for a private look; never publish them):
   the tool's own summary, the task × harness matrix and one page per trial. Which trials count follows
   `tb2/x86/analyze.py` and `hb/x86/analyze.py`. Every string is scrubbed first (keys, tokens, account ids, ARNs, resource ids,
   private IPs / hosts, home paths, emails, the private gitleaks names); counts and the final grep go to `--scan` (SCAN.md).
   The build stops if anything is left. These subpages are English-label log pages: do not run the i18n build on them.
