# /// script
# requires-python = ">=3.12"
# dependencies = ["matplotlib==3.10.8", "numpy==2.4.2", "svgpath2mpl==1.0.0"]
# ///
"""Render the Browserless results chart (light and dark) from results/chart.json.

Colours, type and logo follow Browserless Brand System V2. Text is set in Geist when static Geist TTFs
(Geist-400.ttf, Geist-500.ttf, Geist-600.ttf, Geist-700.ttf) are in the directory named by GEIST_FONT_DIR;
otherwise the system sans-serif is used.
"""
from __future__ import annotations

import json
import os
import re
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.font_manager import FontProperties  # noqa: E402
from matplotlib.patches import PathPatch  # noqa: E402
from svgpath2mpl import parse_path  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = ROOT / "results/chart.json"
OUT = ROOT / "plots"

# Brand System V2 theme roles. Dark ("Lights Out") is the brand default; light is "IDE Paper".
THEMES = {
    "dark": {
        "ground": "#0F172A",  # prussian-500 canvas
        "heading": "#FFFFFF",
        "body": "#E2E8F0",  # alice-500
        "muted": "#9BA1AC",  # dark muted-foreground
        "eyebrow": "#DDDF00",  # cyber-lime-500
        "line": "#4A3781",  # terminal-violet-800 grid line
        "accent": "#818CF8",  # periwinkle-500
        "other": "#3C4353",  # prussian-400
        "other_text": "#B7BBC5",  # alice-600
        "logo": "browserless-wordmark-dark-bg.svg",
    },
    "light": {
        "ground": "#F8FAFC",  # slate-50 canvas
        "heading": "#0B0C1D",  # prussian-900
        "body": "#3C4353",  # prussian-400
        "muted": "#6B7280",  # light muted-foreground
        "eyebrow": "#6B7280",  # eyebrows are gray on light
        "line": "#E2E8F0",  # alice-500 grid line
        "accent": "#51589F",  # periwinkle-700
        "other": "#CFD3D9",  # prussian-100
        "other_text": "#3C4353",
        "logo": "browserless-wordmark-light-bg.svg",
    },
}


def fonts() -> dict[int, FontProperties]:
    directory = os.environ.get("GEIST_FONT_DIR")
    result = {}
    for weight in (400, 500, 600, 700):
        path = Path(directory) / f"Geist-{weight}.ttf" if directory else None
        if path and path.exists():
            result[weight] = FontProperties(fname=path)
        else:
            result[weight] = FontProperties(family=["Geist", "Helvetica Neue", "Arial", "DejaVu Sans"], weight=weight)
    return result


def draw_logo(fig, name: str, rect: list[float]) -> None:
    svg = (OUT / name).read_text()
    width, height = (float(v) for v in re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg).groups())
    ax = fig.add_axes(rect)
    for match in re.finditer(r"<path\b([^>]*)/?>", svg):
        attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', match.group(1)))
        colour = {"white": "#FFFFFF"}.get(attrs.get("fill"), attrs.get("fill", "#000000"))
        ax.add_patch(PathPatch(parse_path(attrs["d"]), facecolor=colour, edgecolor="none"))
    ax.set_xlim(0, width)
    ax.set_ylim(height, 0)
    ax.set_aspect("equal", anchor="NE")
    ax.axis("off")


def render(rows: list[dict], meta: dict, theme: str, font: dict[int, FontProperties]) -> None:
    t = THEMES[theme]
    rows = sorted(rows, key=lambda r: r["score"])
    fig, ax = plt.subplots(figsize=(10, 0.6 * len(rows) + 2.4), dpi=200)
    fig.patch.set_facecolor(t["ground"])
    ax.set_facecolor(t["ground"])
    y = np.arange(len(rows))
    ax.barh(y, [r["score"] for r in rows], height=0.6, zorder=2,
            color=[t["accent"] if r["browserless"] else t["other"] for r in rows])
    for i, r in enumerate(rows):
        ax.text(r["score"] + 0.8, i, f'{r["score"]:.1f}%', va="center", ha="left", fontsize=11,
                fontproperties=font[700 if r["browserless"] else 400],
                color=t["heading"] if r["browserless"] else t["other_text"])
    ax.set_yticks(y, [r["label"] for r in rows])
    for label, r in zip(ax.get_yticklabels(), rows):
        label.set_fontproperties(font[600 if r["browserless"] else 400])
        label.set_fontsize(11.5)
        label.set_color(t["heading"] if r["browserless"] else t["body"])
    ax.set_xlim(0, 100)
    ax.set_xticks(range(0, 101, 20), [f"{v}%" for v in range(0, 101, 20)])
    for label in ax.get_xticklabels():
        label.set_fontproperties(font[400])
        label.set_fontsize(9.5)
        label.set_color(t["muted"])
    ax.xaxis.grid(True, color=t["line"], linewidth=1, zorder=0)
    ax.tick_params(axis="both", length=0, pad=8)
    for spine in ax.spines.values():
        spine.set_visible(False)

    fig.text(0.03, 0.955, "STEALTH BENCH V2", fontproperties=font[700], fontsize=9, color=t["eyebrow"],
             va="top")
    fig.text(0.03, 0.915, "Protected sites with usable content after 60 seconds", fontproperties=font[700],
             fontsize=18, color=t["heading"], va="top")
    fig.text(0.03, 0.855, "Share of 100 protected sites, two passes each, judged from the page after 60 seconds",
             fontproperties=font[400], fontsize=10.5, color=t["body"], va="top")
    fig.text(0.03, 0.025, textwrap.fill(meta["footnote"], 140), fontproperties=font[400], fontsize=8,
             color=t["muted"], va="bottom")
    draw_logo(fig, t["logo"], [0.80, 0.895, 0.17, 0.06])
    fig.subplots_adjust(left=0.3, right=0.95, top=0.78, bottom=0.13)
    fig.savefig(OUT / f"stealth_v2_browserless_{theme}.png", facecolor=t["ground"])
    plt.close(fig)


def main() -> None:
    data = json.loads(SUMMARY.read_text())
    font = fonts()
    for theme in THEMES:
        render(data["rows"], data, theme, font)
    print("wrote", sorted(p.name for p in OUT.glob("stealth_v2_browserless_*.png")))


if __name__ == "__main__":
    main()
