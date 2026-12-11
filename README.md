# Stealth Bench V2: Browserless

Browser Use's [Stealth Bench V2](https://github.com/browser-use/benchmark/tree/codex/stealth-bench-v2/stealth_bench)
rerun against Browserless with the benchmark's own probe, judge and scoring.

This repository holds only Browserless's own work: a patch, two helper scripts, the results and the chart. The
benchmark itself stays in Browser Use's repository; [`setup.sh`](setup.sh) fetches it at a pinned commit and applies
the patch.

## TL;DR

**Where the original benchmark falls short**

- **The site list favors Browser Use.** The 100 sites were picked from those where Browser Use's own cloud had
  historically beaten stock Chromium, so they aren't a representative sample of the web.
- **Browserless was run without its recommended settings.** The benchmark connects to Browserless with the default
  Linux identity. Sites that flag that identity block it, even though Browserless has a documented setting for this.
- **Every provider was run by one competitor.** All the published numbers come from Browser Use's own runs.

**What changed**

- `--browser browserless` adds `emulationOs=windows`, Browserless's recommended setup for sites that flag the default
  Linux identity. The Browserless endpoint can also be set with `BROWSERLESS_WS_ENDPOINT`.
- The sites, probe, judge and scoring are unchanged from upstream. [BROWSERLESS.md](BROWSERLESS.md) lists every change.
- We reran Browserless only. The other providers' numbers are Browser Use's published results from September 2026.

**Results**

- **Browserless reached content on 94.5% of attempts (189/200), first of every provider.** Browser Use Cloud is next
  at 90.5%.
- With the benchmark's own Browserless setup, our run scored 82.0%. Browser Use's run of Browserless scored 77.5%.
- The 11 attempts that still fail are on 6 sites: 3 with PerimeterX press-and-hold, 2 with Cloudflare blocks and 1
  behind a login wall.

## Reproduce

Requirements: git, Python 3.12 (pass `--python 3.12`, or uv may pick a Python with no `pydantic-core` wheel),
[uv](https://docs.astral.sh/uv/), an OpenAI key for the judge (`gpt-5.6-luna`) and a Browserless API key. Published
runs are made from the SFO region.

```bash
cp .env.example .env   # set OPENAI_API_KEY and BROWSERLESS_API_KEY; BROWSERLESS_WS_ENDPOINT is optional (default SFO)
./setup.sh             # fetches browser-use/benchmark into upstream/ and applies patches/browserless.patch
cd upstream

# 1. Two-task plumbing check
uv run --python 3.12 --locked --script stealth_bench/run.py --browser browserless \
  --task-ids shs100-001,shs100-002 --repetitions 1

# 2. Scored run: 100 sites, two passes, five sessions at a time
uv run --python 3.12 --locked --script stealth_bench/run.py --browser browserless --repetitions 2 --concurrency 5
```

Raw output goes to `upstream/run_data/stealth_v2/`, which is never committed. It holds decrypted tasks and page
content, so keep it private: upstream asks that decrypted tasks are never published.

## Results

Share of the 100 sites where genuine content was visible after 60 seconds, as judged by `gpt-5.6-luna`. Every site
stays in the denominator.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="plots/stealth_v2_browserless_dark.png">
  <img alt="Stealth Bench V2 results: Browserless 94.5%, Browser Use Cloud 90.5%, Anchor 82%, Kernel 80.5%, Browserbase 78.5%, Steel 74.5%, Hyperbrowser 73.5%" src="plots/stealth_v2_browserless_light.png" width="100%">
</picture>

| Provider | Score | Source |
| --- | ---: | --- |
| **Browserless (recommended setup)** | **94.5%** (189/200) | This repository, SFO region, 2026-11-30 |
| Browser Use Cloud | 90.5% | Browser Use, 2 passes, 2026-09-25 |
| Browserless (benchmark setup) | 82.0% (164/200) | This repository, SFO region, 2026-11-30 |
| Anchor | 82% | Browser Use, 2 passes, 2026-09-25 |
| Kernel | 80.5% | Browser Use, 2 passes, 2026-09-25 |
| Browserbase (standard) | 78.5% | Browser Use, 2 passes, 2026-09-25 |
| Browserless (Browser Use's run) | 77.5% | Browser Use, 2 passes, 2026-09-25 |
| Steel | 74.5% | Browser Use, 2 passes, 2026-09-25 |
| Hyperbrowser | 73.5% | Browser Use, 2 passes, 2026-09-25 |

`--browser browserless` uses the recommended setup: the benchmark's Browserless connection plus
`emulationOs=windows`. The published run used the benchmark's own connection first, then reran each failed attempt
with `emulationOs=windows` and kept the reruns that reached content
([`merge_recommended.py`](overlay/stealth_bench/merge_recommended.py)). Per-attempt outcomes are in
[`results/`](results/): `results.json` (each row's `configuration` names the setup that produced it),
`results.original.json` and `summary.json`. Regenerate the chart with
`uv run --python 3.12 --script scripts/generate_browserless_plot.py` (set `GEIST_FONT_DIR` to a folder of static
Geist TTFs for brand type).

## Related benchmarks

Part of the Browserless benchmarks:

- [browser-benchmark](https://github.com/browserless/browser-benchmark): the code and runs behind [cloudbrowserbenchmark.com](https://cloudbrowserbenchmark.com)
- [benchmarks](https://github.com/browserless/benchmarks): provider performance benchmarks referenced in our blog posts
- [stealth-browser-fingerprint-benchmark](https://github.com/browserless/stealth-browser-fingerprint-benchmark): the ScrapeOps fingerprint benchmark, rerun against Browserless

## License

Everything in this repository is MIT licensed, see [LICENSE](LICENSE). It covers only Browserless's own files. The
benchmark that `setup.sh` downloads belongs to Browser Use and is not part of this repository or its license.
