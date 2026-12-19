"""Shared chart style for reports/figures and the slide deck.

Palette: the data-viz reference palette (light mode, chart surface #fcfcfb). Categorical slots are assigned to
entities in a fixed order and never by rank, so a channel keeps its colour in every chart. Single-series charts use
slot 1 (blue). Polarity (growth up/down) uses the blue <-> red diverging pair.
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

SURFACE, INK, INK_2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
BLUE, ORANGE, AQUA, YELLOW, RED = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e34948"
GOOD = "#006300"
# Fixed entity -> colour. Tele Sales (0.3% of sales) shares the "other" grey wherever it is shown.
CHANNEL_COLORS = {"Direct Sales": BLUE, "Partners": ORANGE, "Internet": AQUA, "Tele Sales": MUTED}

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "font.family": "sans-serif", "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"],
    "font.size": 10, "text.color": INK, "axes.labelcolor": INK_2, "axes.edgecolor": AXIS,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 10,
    "xtick.color": MUTED, "ytick.color": MUTED, "xtick.labelcolor": INK_2, "ytick.labelcolor": INK_2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": False, "lines.linewidth": 2,
})


def millions(value: float, _pos=None) -> str:
    if value == 0:
        return "$0"
    sign, value = ("−" if value < 0 else ""), abs(value)
    if value >= 1e6:
        return f"{sign}${value / 1e6:,.{0 if value % 1e6 == 0 else 1}f}M"
    return f"{sign}${value / 1e3:,.0f}K"


def signed_millions(value: float) -> str:
    return f"{'+' if value >= 0 else chr(0x2212)}${abs(value) / 1e6:.2f}M"


def percent_axis(ax, axis: str = "x") -> None:
    (ax.xaxis if axis == "x" else ax.yaxis).set_major_formatter(FuncFormatter(lambda v, _p: f"{v:.0f}%"))


def legend_above(ax, ncol: int = 3) -> None:
    """Legend in a row between the title and the plot, so it never covers data."""
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=ncol, fontsize=9, handlelength=1.5, borderaxespad=0.2)


def money_axis(ax, axis: str = "y") -> None:
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(FuncFormatter(millions))


def clean(ax, grid_axis: str = "y") -> None:
    """Recessive chrome: gridlines only along the value axis, no tick marks."""
    ax.grid(axis="x" if grid_axis == "y" else "y", visible=False)
    ax.tick_params(length=0)


def note(fig, text: str) -> None:
    fig.text(0.01, 0.01, text, color=MUTED, fontsize=8, ha="left", va="bottom")


def save(fig, path) -> None:
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
