# Browserless changes

## Upstream

- Source: [browser-use/benchmark](https://github.com/browser-use/benchmark), branch `codex/stealth-bench-v2`
- Commit: `74b427184d84b0df391a9c337def5aadf115a893`, pinned in [`setup.sh`](setup.sh)
- Only Stealth Bench V2 is used. Results feed the "Other Benchmarks" page of
  [browserless/browser-benchmark](https://github.com/browserless/browser-benchmark).

## Changes

| File | Change | Why |
| --- | --- | --- |
| [`patches/browserless.patch`](patches/browserless.patch) | `BROWSERLESS_WS_ENDPOINT` selects the Browserless base endpoint (default `wss://production-sfo.browserless.io`, as upstream) and is recorded in the run's provider configuration | Upstream hard-codes SFO. Our harness reads the same variable, so a run from another region can use its nearest fleet. |
| [`patches/browserless.patch`](patches/browserless.patch) | `--browser browserless` adds `emulationOs=windows` to the stealth connection (probe option `emulation_os`, `windows` or `macos`) | Browserless's recommended setup: its documented fix when a site flags the default Linux identity. |
| [`overlay/stealth_bench/merge_recommended.py`](overlay/stealth_bench/merge_recommended.py) | Swaps in recommended-setup reruns for failed attempts and keeps the originals in `results.original.json` | How the published recommended-setup results were built. |
| [`overlay/stealth_bench/browserless_variants.py`](overlay/stealth_bench/browserless_variants.py) | Reruns chosen tasks with alternative Browserless connection settings through the unchanged probe and judge | Diagnostic only. |
| [`scripts/generate_browserless_plot.py`](scripts/generate_browserless_plot.py) | Renders the results chart in Browserless brand colours | Standalone; reads `results/chart.json`. |

`setup.sh` copies the `overlay/` files into `upstream/stealth_bench/`. Nothing else in upstream changes.

Apart from OS emulation, the Browserless connection matches upstream and the Browserless docs: the `/stealth` route,
`proxy=residential&proxyCountry=us`, `solveCaptchas=true` and `timeout=300000`. Stealth routes keep a sticky
proxy IP by default, so `proxySticky` isn't needed.

Settings our own benchmark harness uses that can't be applied here: `humanlike` and `blockConsentModals` exist only for
BrowserQL, and this benchmark drives a CDP session through Playwright.

Checked and left as upstream: the probe opens a new tab instead of reusing the session's default page, which the
Browserless docs recommend for receiving `Browserless.captchaAutoSolved` events. The probe never listens for that
event. In a probe-only check on 2026-11-29 (tasks `shs100-002` to `shs100-011`, one run each), both versions reached
content on every task, so the tab choice doesn't change the result.
