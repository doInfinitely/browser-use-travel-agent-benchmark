"""Generate a visual benchmark report from the 250-step run."""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

REPORT_PATH = Path("outputs/reports/report_20260302_101247_7b0f7aa8.json")
OUTPUT_DIR = Path("outputs/reports")


def load_report():
    return json.loads(REPORT_PATH.read_text())


def render_overview(report, ax):
    """Overall score donut chart."""
    results = report["results"]
    passed = sum(1 for r in results if r["verification"]["verdict"] == "pass")
    partial = sum(1 for r in results if r["verification"]["verdict"] == "partial")
    failed = sum(1 for r in results if r["verification"]["verdict"] == "fail")

    sizes = [passed, partial, failed]
    colors = ["#4CAF50", "#FF9800", "#f44336"]
    labels = [f"Pass ({passed})", f"Partial ({partial})", f"Fail ({failed})"]

    wedges, texts, autotexts = ax.pie(
        sizes, labels=labels, colors=colors, autopct="%1.0f%%",
        startangle=90, pctdistance=0.75,
        textprops={"fontsize": 11, "fontweight": "bold"},
    )
    # Donut hole
    centre = plt.Circle((0, 0), 0.5, fc="white")
    ax.add_patch(centre)

    avg_score = np.mean([r["verification"]["score"] for r in results])
    ax.text(0, 0, f"{avg_score:.0%}", ha="center", va="center",
            fontsize=28, fontweight="bold", color="#333")
    ax.set_title("Overall Results", fontsize=14, fontweight="bold", pad=15)


def render_category_bars(report, ax):
    """Horizontal bar chart by category."""
    results = report["results"]
    cats = {}
    for r in results:
        cat = r["task"]["category"].replace("_", " ").title()
        cats.setdefault(cat, []).append(r["verification"]["score"])

    cat_names = list(cats.keys())
    cat_avgs = [np.mean(v) for v in cats.values()]

    colors = ["#4CAF50" if s >= 0.7 else "#FF9800" if s >= 0.3 else "#f44336" for s in cat_avgs]

    y_pos = np.arange(len(cat_names))
    bars = ax.barh(y_pos, cat_avgs, color=colors, height=0.6, edgecolor="#333", linewidth=0.5)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(cat_names, fontsize=11)
    ax.set_xlim(0, 1.0)
    ax.set_xlabel("Average Score", fontsize=11)
    ax.set_title("Score by Category", fontsize=14, fontweight="bold", pad=15)

    for bar, score in zip(bars, cat_avgs):
        ax.text(bar.get_width() + 0.02, bar.get_y() + bar.get_height() / 2,
                f"{score:.0%}", va="center", fontsize=11, fontweight="bold")

    ax.invert_yaxis()
    ax.grid(axis="x", alpha=0.3, linestyle="--")
    ax.set_axisbelow(True)


def render_difficulty_bars(report, ax):
    """Grouped bar chart by difficulty."""
    results = report["results"]
    diffs = {"easy": [], "medium": [], "hard": []}
    for r in results:
        d = r["task"]["difficulty"]
        diffs[d].append(r["verification"]["score"])

    labels = ["Easy", "Medium", "Hard"]
    avgs = [np.mean(diffs[d]) for d in ["easy", "medium", "hard"]]
    colors = ["#4CAF50", "#FF9800", "#f44336"]

    bars = ax.bar(labels, avgs, color=colors, width=0.5, edgecolor="#333", linewidth=0.5)
    ax.set_ylim(0, 1.0)
    ax.set_ylabel("Average Score", fontsize=11)
    ax.set_title("Score by Difficulty", fontsize=14, fontweight="bold", pad=15)

    for bar, score in zip(bars, avgs):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.02,
                f"{score:.0%}", ha="center", fontsize=12, fontweight="bold")

    ax.grid(axis="y", alpha=0.3, linestyle="--")
    ax.set_axisbelow(True)


def render_task_timeline(report, ax):
    """Horizontal bar chart showing duration per task, colored by verdict."""
    results = report["results"]

    task_names = []
    durations = []
    colors = []
    verdict_map = {"pass": "#4CAF50", "partial": "#FF9800", "fail": "#f44336"}

    for r in results:
        name = r["task"]["name"]
        if len(name) > 30:
            name = name[:28] + "..."
        task_names.append(name)
        durations.append(r["duration_seconds"])
        colors.append(verdict_map.get(r["verification"]["verdict"], "#999"))

    y_pos = np.arange(len(task_names))
    bars = ax.barh(y_pos, durations, color=colors, height=0.6, edgecolor="#333", linewidth=0.5)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(task_names, fontsize=9)
    ax.set_xlabel("Duration (seconds)", fontsize=11)
    ax.set_title("Task Duration & Outcome", fontsize=14, fontweight="bold", pad=15)

    for bar, dur, r in zip(bars, durations, results):
        timeout = " [T/O]" if r.get("timed_out") else ""
        score = r["verification"]["score"]
        ax.text(bar.get_width() + 3, bar.get_y() + bar.get_height() / 2,
                f"{dur:.0f}s ({score:.0%}){timeout}", va="center", fontsize=8)

    ax.invert_yaxis()
    ax.grid(axis="x", alpha=0.3, linestyle="--")
    ax.set_axisbelow(True)


def render_criteria_heatmap(report, ax):
    """Show criteria pass/fail as a heatmap grid."""
    results = report["results"]

    task_ids = []
    all_criteria = []
    matrix = []

    for r in results:
        tid = r["task"]["task_id"].replace("_", "\n")
        task_ids.append(tid)
        criteria = r["verification"].get("criteria_results", [])
        row = []
        for c in criteria:
            row.append(1 if c["met"] else 0)
        # Pad to same length
        all_criteria.append(len(criteria))
        matrix.append(row)

    max_criteria = max(all_criteria) if all_criteria else 0
    for row in matrix:
        while len(row) < max_criteria:
            row.append(-1)  # No criterion

    data = np.array(matrix)

    cmap = matplotlib.colors.ListedColormap(["#ddd", "#f44336", "#4CAF50"])
    bounds = [-1.5, -0.5, 0.5, 1.5]
    norm = matplotlib.colors.BoundaryNorm(bounds, cmap.N)

    im = ax.imshow(data, cmap=cmap, norm=norm, aspect="auto")

    ax.set_yticks(range(len(task_ids)))
    ax.set_yticklabels(task_ids, fontsize=7)
    ax.set_xlabel("Criterion #", fontsize=10)
    ax.set_xticks(range(max_criteria))
    ax.set_xticklabels([str(i + 1) for i in range(max_criteria)], fontsize=9)
    ax.set_title("Criteria Pass/Fail Heatmap", fontsize=14, fontweight="bold", pad=15)

    # Legend
    legend_patches = [
        mpatches.Patch(color="#4CAF50", label="Met"),
        mpatches.Patch(color="#f44336", label="Not met"),
        mpatches.Patch(color="#ddd", label="N/A"),
    ]
    ax.legend(handles=legend_patches, loc="upper right", fontsize=8)


def main():
    report = load_report()

    fig = plt.figure(figsize=(20, 16), dpi=150)
    fig.suptitle(
        f"Travel Agent Benchmark Report — Run {report['run_id']}\n"
        f"Agent: browser-use Max (BU Max) | Max Steps: 250 | "
        f"Duration: {report['total_duration_seconds']:.0f}s | "
        f"Tasks: {report['total_tasks']}\n"
        f"Grader: Claude Sonnet 4 (claude-sonnet-4-20250514)",
        fontsize=14, fontweight="bold", y=0.99,
    )

    gs = fig.add_gridspec(2, 3, hspace=0.35, wspace=0.4, top=0.92)

    ax1 = fig.add_subplot(gs[0, 0])
    render_overview(report, ax1)

    ax2 = fig.add_subplot(gs[0, 1])
    render_category_bars(report, ax2)

    ax3 = fig.add_subplot(gs[0, 2])
    render_difficulty_bars(report, ax3)

    ax4 = fig.add_subplot(gs[1, 0:2])
    render_task_timeline(report, ax4)

    ax5 = fig.add_subplot(gs[1, 2])
    render_criteria_heatmap(report, ax5)

    output = OUTPUT_DIR / "benchmark_visual_report.png"
    plt.savefig(output, dpi=150, bbox_inches="tight", facecolor="white")
    print(f"Visual report saved to: {output}")


if __name__ == "__main__":
    main()
