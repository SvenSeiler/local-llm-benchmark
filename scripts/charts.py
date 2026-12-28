"""Draws all charts from results/summary.json into charts/ (PNG for the web, SVG and EPS for print). Needs matplotlib."""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from aggregate import wilson

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "charts"
MODELS = json.loads((ROOT / "config/models.json").read_text(encoding="utf-8"))
S = json.loads((ROOT / "results/summary.json").read_text(encoding="utf-8"))
NAME = {m: c["name"].replace(" (abliterated, previous setup)", "\n(abliterated, previous)").replace("(previous setup)", "(previous)") for m, c in MODELS.items()}
LOCAL, CLOUD, YELLOW, GREY = "#257de0", "#f47230", "#f2a600", "#c2c2c2"
INK, MUTED, GRID = "#191919", "#666666", "#e7e7e7"
WHERE = [(LOCAL, "local, on the NVIDIA GB10"), (CLOUD, "cloud")]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "text.color": INK, "axes.edgecolor": GREY, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": INK, "ps.fonttype": 42, "axes.axisbelow": True})


def color(m):
    return CLOUD if MODELS[m].get("cloud") else LOCAL


def save(fig, name, title, sub, legend=None, layout=True):
    h = fig.get_figheight()
    if layout:
        fig.tight_layout(rect=(0, 0, 1, 1 - (0.86 if legend else 0.6) / h))
    fig.text(0.012, 1 - 0.12 / h, title, fontsize=12.5, fontweight="bold", va="top")
    fig.text(0.012, 1 - 0.38 / h, sub, fontsize=9, color=MUTED, va="top")
    if legend:
        fig.legend([plt.Line2D([], [], marker="s", ls="", ms=7, color=c) for c, _ in legend], [t for _, t in legend], loc="upper left",
                   bbox_to_anchor=(0.0, 1 - 0.55 / h), ncol=5, frameon=False, fontsize=9, handletextpad=0.2, columnspacing=1.4)
    for ext in ("png", "svg", "eps"):
        fig.savefig(OUT / f"{name}.{ext}", dpi=200, facecolor="white", metadata={"Date": None} if ext == "svg" else None)
    plt.close(fig)


def rows(ax, ms):
    ax.set_yticks(range(len(ms)), [NAME[m] for m in ms])
    ax.invert_yaxis()
    ax.tick_params(length=0)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.spines[["top", "right", "bottom"]].set_visible(False)


def bars(name, title, sub, solved, of, asked=lambda e: None):
    """Share of solved tasks with 95 % interval."""
    ms = sorted((m for m in S if solved(S[m]) is not None), key=lambda m: -solved(S[m]) / (asked(S[m]) or of))
    fig, ax = plt.subplots(figsize=(8, 1.5 + 0.34 * len(ms)))
    for i, m in enumerate(ms):
        k = solved(S[m])
        n = asked(S[m]) or of
        lo, hi = wilson(k, n)
        ax.barh(i, 100 * k / n, height=0.62, color=color(m))
        ax.plot([abs(lo), hi], [i, i], color=INK, lw=1.1)
        ax.text(max(hi, 100 * k / n) + 1.5, i, f"{k} of {n}" + ("*" if n < of else ""), va="center", fontsize=9)
    rows(ax, ms)
    ax.set_xlim(0, 114)
    ax.set_xticks(range(0, 101, 20))
    ax.set_xlabel("Tasks solved, %")
    save(fig, name, title, sub, WHERE)


def knowledge():
    ms = sorted((m for m in S if "knowledge" in S[m]), key=lambda m: -S[m]["knowledge"]["correct"])
    parts = [(LOCAL, "correct", "correct"), (YELLOW, "partly correct", "partial"), (GREY, "no answer", "not_attempted"), (CLOUD, "wrong", "incorrect")]
    fig, ax = plt.subplots(figsize=(8, 1.5 + 0.34 * len(ms)))
    for i, m in enumerate(ms):
        left = 0
        for c, _, k in parts:
            v = S[m]["knowledge"][k]
            ax.barh(i, v, left=left, height=0.62, color=c, edgecolor="white", lw=1.5)
            if v > 15:
                ax.text(left + v / 2, i, v, ha="center", va="center", fontsize=8.5, color="white" if c == LOCAL else INK)
            left += v
    rows(ax, ms)
    ax.set_xlim(0, 300)
    ax.set_xlabel("Questions")
    save(fig, "5_knowledge", "Knowledge: correct, wrong, or honest about not knowing", "AA-Omniscience, 300 difficult questions", [(c, t) for c, t, _ in parts])


def scatter(name, title, sub, x, xlabel, offsets, left=1.25, right=1.35):
    ms = [m for m in S if "tools_five_trials" in S[m]]
    fig, ax = plt.subplots(figsize=(8, 4.8))
    for m in ms:
        px, py = x(S[m]), S[m]["tools_five_trials"]["solved_all_5"]
        ax.plot(px, py, "o", ms=10, color=color(m), mec="white", mew=1.5, clip_on=False, zorder=3)
        dx, dy, ha = offsets.get(m, (10, 0, "left"))
        ax.annotate(NAME[m], (px, py), (dx, dy), textcoords="offset points", ha=ha, va="center", fontsize=9)
    xs = [x(S[m]) for m in ms]
    ax.set_xscale("log")
    ax.set_xlim(min(xs) / left, max(xs) * right)
    ax.set_ylim(-1.5, 32)
    ax.grid(color=GRID, lw=0.8)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(length=0, which="both")
    ax.xaxis.set_major_locator(matplotlib.ticker.LogLocator(subs=(1, 2, 5)))
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:g}")
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Solved in all 5 trials, of 30")
    save(fig, name, title, sub, WHERE)


def memory():
    """Schematic: separate memory pools versus the shared pool of the GB10."""
    fig, ax = plt.subplots(figsize=(8, 3.5))
    ax.set(xlim=(0, 100), ylim=(0, 40))
    ax.axis("off")

    def box(x, y, w, h, text, face, ink="white", size=9.5):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1", fc=face, ec="none"))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", color=ink, fontsize=size)

    def link(x1, y1, x2, y2):
        ax.annotate("", (x2, y2), (x1, y1), arrowprops={"arrowstyle": "<->", "color": INK, "lw": 1.3})
    ax.text(0, 38, "PC with a graphics card", fontweight="bold", va="center")
    box(0, 22, 17, 11, "CPU", MUTED)
    box(28, 22, 17, 11, "GPU", LOCAL)
    box(0, 3, 17, 12, "System\nmemory", GRID, INK)
    box(28, 3, 17, 12, "Graphics\nmemory", GRID, INK)
    link(8.5, 15.3, 8.5, 21.7)
    link(36.5, 15.3, 36.5, 21.7)
    link(17.3, 27.5, 27.7, 27.5)
    ax.text(22.5, 29.2, "PCIe", ha="center", fontsize=8.5, color=MUTED)
    ax.text(55, 38, "NVIDIA GB10 Grace Blackwell Superchip", fontweight="bold", va="center")
    box(55, 22, 20, 11, "Grace CPU\n20 Arm cores", MUTED)
    box(80, 22, 20, 11, "Blackwell GPU", LOCAL)
    box(55, 3, 45, 12, "128 GB unified memory (LPDDR5x), 273 GB/s\nshared by CPU and GPU", GRID, INK)
    link(75.3, 27.5, 79.7, 27.5)
    link(65, 15.3, 65, 21.7)
    link(90, 15.3, 90, 21.7)
    fig.subplots_adjust(0.02, 0.02, 0.98, 0.82)
    save(fig, "1_shared_memory", "One memory pool instead of two", "Simplified. A model has to fit into the memory its GPU can use", layout=False)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    memory()
    bars("2_tool_use_five_trials", "Tool use: solved five times out of five", "AutomationBench 1.5: 30 tasks, solved only if all 5 trials pass. Line = 95 % interval",
         lambda e: e.get("tools_five_trials", {}).get("solved_all_5"), 30)
    bars("3_tool_use_one_trial", "Tool use: solved in one attempt", "AutomationBench 1.0.6: 60 other tasks, one trial each. Line = 95 % interval", lambda e: e["tools_one_trial"]["solved"], 60)
    bars("4_coding", "Coding", "LiveCodeBench: 30 medium and hard tasks. Line = 95 % interval. * Other answers never arrived", lambda e: e["coding"]["solved"], 30, lambda e: e["coding"]["of"])
    knowledge()
    scatter("6_quality_speed", "Quality and speed", "Five-trial tool-use test; tokens per second per request, four requests in parallel", lambda e: e["tokens_per_second"],
            "Tokens per second (logarithmic)", {"glimmer15frei": (-10, 5, "right"), "glimmer15": (10, -4, "left"), "ergo": (-10, 0, "right"), "haiku55": (-10, 0, "right"), "sonnet56": (10, 5, "left"), "opus56": (-10, 4, "right"), "kimik31": (10, -5, "left")})
    scatter("7_quality_cost", "Quality and cost", "Five-trial tool-use test. Local: device, setup and power over 5 years at 6 active hours per day", lambda e: e["cent_per_solved_run"],
            "Euro cent per solved run (logarithmic)", {"glimmer15frei": (-10, 6, "right"), "glimmer15": (-10, -5, "right"), "gemma31b": (-10, 0, "right"), "opus56": (-10, 6, "right"), "gpt63": (-10, -5, "right"), "kimik31": (10, -4, "left"), "sonnet56": (-10, 0, "right"), "grok47": (-10, 0, "right"), "ergo": (-10, 0, "right")}, 4.2, 2.6)
    print(f"{len(list(OUT.glob('*.png')))} charts in {OUT}")
