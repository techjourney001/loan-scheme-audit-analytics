"""Charts for the README and the management report."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from schemeaudit.config import IMAGES_DIR

BLUE, GREY = "#257de0", "#b3b3b3"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
STATUS = {"Red": "#dc3c3d", "Amber": "#fbb315", "Green": "#e3f1e5"}

plt.rcParams.update(
    {
        "figure.dpi": 160,
        "font.size": 10,
        "text.color": INK,
        "axes.labelcolor": MUTED,
        "axes.edgecolor": GRID,
        "xtick.color": MUTED,
        "ytick.color": INK,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.axisbelow": True,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
    }
)


def save(fig, name: str, title: str) -> None:
    fig.suptitle(title, x=0.015, ha="left", fontsize=12, fontweight="bold")
    fig.tight_layout()
    IMAGES_DIR.mkdir(exist_ok=True)
    fig.savefig(IMAGES_DIR / f"{name}.png")
    plt.close(fig)


def matrix(status: pd.DataFrame, title: str) -> None:
    lenders = sorted(status["lender"].unique())
    rules = status.drop_duplicates("rule_id").sort_values("rule_id")
    fig, ax = plt.subplots(figsize=(11, 5.2))
    for i, rule in enumerate(rules["rule_id"]):
        for j, lender in enumerate(lenders):
            r = status[(status["rule_id"] == rule) & (status["lender"] == lender)].iloc[0]
            ax.add_patch(plt.Rectangle((j + 0.02, i + 0.04), 0.96, 0.92, color=STATUS[r["status"]], linewidth=0))
            if r["status"] != "Green":
                ax.text(
                    j + 0.5,
                    i + 0.5,
                    f"{r['status']} {r['breach_rate']:.1%}",
                    ha="center",
                    va="center",
                    fontsize=8,
                    color="white" if r["status"] == "Red" else INK,
                    fontweight="bold",
                )
    ax.set_xlim(0, len(lenders))
    ax.set_ylim(len(rules), 0)
    ax.set_xticks([j + 0.5 for j in range(len(lenders))], [name.replace(" ", "\n") for name in lenders], color=INK)
    ax.set_yticks([i + 0.5 for i in range(len(rules))], [f"{r.clause}  {r.rule}" for r in rules.itertuples()])
    ax.xaxis.tick_top()
    ax.spines["bottom"].set_visible(False)
    save(fig, "status_matrix", title)


def count_or_rate(status: pd.DataFrame, title: str) -> None:
    loans = status[status["rule_id"].between("R01", "R08")]
    g = loans.groupby("lender").agg(breaches=("breaches", "sum"), checked=("checked", "first"))
    g["rate"] = 100 * g["breaches"] / g["checked"]
    g = g.sort_values("rate")
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    for ax, column, label, fmt in (
        (axes[0], "breaches", "Loan breaches found", "{:,.0f}"),
        (axes[1], "rate", "Breaches per 100 loans", "{:.1f}"),
    ):
        bars = ax.barh(g.index, g[column], height=0.5, color=[BLUE if n == g.index[-1] else GREY for n in g.index])
        ax.bar_label(bars, [fmt.format(v) for v in g[column]], padding=4)
        ax.set_title(label, loc="left", fontsize=10, color=MUTED)
        ax.set_xlim(0, g[column].max() * 1.15)
        ax.grid(True, axis="x")
    save(fig, "count_or_rate", title)


def estimate(result: dict, title: str) -> None:
    fig, ax = plt.subplots(figsize=(9, 2.3))
    ax.hlines(1, result["error_rate"], result["upper_limit_rate"], color=BLUE, linewidth=2)
    for y, x, colour, text in (
        (1, result["error_rate"], BLUE, f"{result['error_rate']:.1%}"),
        (0, result["rate_if_targeted_items_were_mixed_in"], GREY, f"{result['rate_if_targeted_items_were_mixed_in']:.1%}"),
    ):
        ax.plot(x, y, "o", markersize=9, color=colour, markeredgecolor="white", markeredgewidth=1.5)
        ax.text(x, y + 0.25, text, ha="center")
    ax.plot([result["upper_limit_rate"]] * 2, [0.88, 1.12], color=BLUE, linewidth=2)
    ax.text(result["upper_limit_rate"] + 0.002, 1, f"At most {result['upper_limit_rate']:.1%}, with 95% confidence", va="center")
    ax.set_yticks([1, 0], ["Random files only", "Targeted files mixed in"])
    ax.set_ylim(-0.5, 1.6)
    ax.set_xlim(0, 0.14)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_xlabel("Share of lending not supported by the file")
    ax.grid(True, axis="x")
    save(fig, "estimate", title)
