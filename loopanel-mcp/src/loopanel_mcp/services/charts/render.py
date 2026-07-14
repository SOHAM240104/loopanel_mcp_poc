from __future__ import annotations

import io
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

# Cool research palette (avoid purple / cream-terracotta AI defaults).
INK = "#1B2430"
MUTED = "#5C6675"
GRID = "#E4E8EE"
PAPER = "#F8FAFC"
ACCENT = "#0F6E6A"
SENTIMENT_COLORS = {
    "Negative": "#C93C37",
    "Positive": "#2A8F6A",
    "Neutral": "#6B7585",
}
BAR_COLORS = ["#0F6E6A", "#1F4E79", "#C45C26", "#5B4B8A", "#2A8F6A", "#6B7585"]


def _style(ax) -> None:
    ax.set_facecolor(PAPER)
    ax.tick_params(colors=MUTED, labelsize=9)
    for spine in ax.spines.values():
        spine.set_color(GRID)
    ax.title.set_color(INK)
    ax.xaxis.label.set_color(MUTED)
    ax.yaxis.label.set_color(MUTED)


def _figure(width: float = 7.2, height: float = 4.2):
    fig, ax = plt.subplots(figsize=(width, height), dpi=160)
    fig.patch.set_facecolor(PAPER)
    _style(ax)
    return fig, ax


def _to_png(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(
        buf,
        format="png",
        bbox_inches="tight",
        facecolor=fig.get_facecolor(),
        edgecolor="none",
    )
    plt.close(fig)
    return buf.getvalue()


def save_png(data: bytes, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def render_pie(title: str, slices: list[tuple[str, int]]) -> bytes:
    labels = [name for name, value in slices if value > 0]
    values = [value for _, value in slices if value > 0]
    if not values:
        labels, values = ["No data"], [1]
    colors = [SENTIMENT_COLORS.get(label, ACCENT) for label in labels]
    fig, ax = _figure(6.4, 4.4)
    wedges, texts, autotexts = ax.pie(
        values,
        labels=labels,
        colors=colors,
        autopct=lambda pct: f"{pct:.0f}%" if pct >= 4 else "",
        startangle=90,
        wedgeprops={"linewidth": 1.5, "edgecolor": PAPER},
        textprops={"color": INK, "fontsize": 10},
    )
    for text in autotexts:
        text.set_color("white")
        text.set_fontsize(9)
        text.set_fontweight("bold")
    ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
    return _to_png(fig)


def render_bars(title: str, items: list[tuple[str, int]], *, xlabel: str = "Count") -> bytes:
    if not items:
        items = [("No data", 0)]
    labels = [label for label, _ in items][::-1]
    values = [value for _, value in items][::-1]
    fig, ax = _figure(7.4, max(3.2, 0.55 * len(items) + 1.6))
    y = range(len(labels))
    colors = [BAR_COLORS[i % len(BAR_COLORS)] for i in range(len(labels))][::-1]
    bars = ax.barh(y, values, color=colors, height=0.62, edgecolor="none")
    ax.set_yticks(list(y), labels)
    ax.set_xlabel(xlabel)
    ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
    ax.set_xlim(0, max(values + [1]) * 1.18)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for bar, value in zip(bars, values, strict=True):
        ax.text(
            bar.get_width() + max(values + [1]) * 0.02,
            bar.get_y() + bar.get_height() / 2,
            str(value),
            va="center",
            ha="left",
            color=INK,
            fontsize=9,
            fontweight="bold",
        )
    return _to_png(fig)


def render_grouped_compare(
    title: str,
    rows: list[tuple[str, int, int, int]],
) -> bytes:
    """rows: (label, negative, positive, neutral)."""
    if not rows:
        rows = [("none", 0, 0, 0)]
    labels = [row[0] for row in rows]
    neg = [row[1] for row in rows]
    pos = [row[2] for row in rows]
    neu = [row[3] for row in rows]
    x = range(len(labels))
    width = 0.26
    fig, ax = _figure(7.6, 4.4)
    ax.bar(
        [i - width for i in x],
        neg,
        width,
        label="Negative",
        color=SENTIMENT_COLORS["Negative"],
    )
    ax.bar(list(x), pos, width, label="Positive", color=SENTIMENT_COLORS["Positive"])
    ax.bar(
        [i + width for i in x],
        neu,
        width,
        label="Neutral",
        color=SENTIMENT_COLORS["Neutral"],
    )
    ax.set_xticks(list(x), labels, rotation=0)
    ax.set_ylabel("Quotes")
    ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
    ax.legend(frameon=False, fontsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    return _to_png(fig)


def render_timeline(title: str, points: list[tuple[float, str, str]]) -> bytes:
    """points: (minutes, sentiment, short_label)."""
    fig, ax = _figure(8.0, 3.6)
    if not points:
        ax.text(0.5, 0.5, "No moments", ha="center", va="center", color=MUTED)
        ax.set_axis_off()
        ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
        return _to_png(fig)

    minutes = [p[0] for p in points]
    sentiments = [p[1] for p in points]
    colors = [SENTIMENT_COLORS.get(s.capitalize(), ACCENT) for s in sentiments]
    # Jitter y by sentiment lane for readability.
    lane = {"negative": 0, "neutral": 1, "positive": 2}
    ys = [lane.get(s.lower(), 1) for s in sentiments]
    ax.scatter(minutes, ys, c=colors, s=90, zorder=3, edgecolors="white", linewidths=1.2)
    for i in range(len(minutes) - 1):
        ax.plot(
            [minutes[i], minutes[i + 1]],
            [ys[i], ys[i + 1]],
            color=GRID,
            linewidth=1.4,
            zorder=1,
        )
    ax.set_yticks([0, 1, 2], ["Negative", "Neutral", "Positive"])
    ax.set_xlabel("Time in call (minutes)")
    ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    # Soft lane backgrounds
    for y, color in enumerate(
        [SENTIMENT_COLORS["Negative"], SENTIMENT_COLORS["Neutral"], SENTIMENT_COLORS["Positive"]]
    ):
        ax.axhspan(y - 0.4, y + 0.4, color=color, alpha=0.06, zorder=0)
    return _to_png(fig)


def render_dashboard(
    title: str,
    slices: list[tuple[str, int]],
    themes: list[tuple[str, int]],
) -> bytes:
    fig, (ax0, ax1) = plt.subplots(1, 2, figsize=(10.5, 4.4), dpi=160)
    fig.patch.set_facecolor(PAPER)
    for ax in (ax0, ax1):
        _style(ax)

    labels = [name for name, value in slices if value > 0] or ["No data"]
    values = [value for _, value in slices if value > 0] or [1]
    colors = [SENTIMENT_COLORS.get(label, ACCENT) for label in labels]
    ax0.pie(
        values,
        labels=labels,
        colors=colors,
        autopct=lambda pct: f"{pct:.0f}%" if pct >= 4 else "",
        startangle=90,
        wedgeprops={"linewidth": 1.5, "edgecolor": PAPER},
        textprops={"color": INK, "fontsize": 9},
    )
    ax0.set_title("Sentiment", fontsize=12, fontweight="bold")

    items = themes or [("No data", 0)]
    t_labels = [label for label, _ in items][::-1]
    t_values = [value for _, value in items][::-1]
    y = range(len(t_labels))
    bar_colors = [BAR_COLORS[i % len(BAR_COLORS)] for i in range(len(t_labels))][::-1]
    ax1.barh(y, t_values, color=bar_colors, height=0.62)
    ax1.set_yticks(list(y), t_labels, fontsize=8)
    ax1.set_title("Theme volume", fontsize=12, fontweight="bold")
    ax1.grid(axis="x", color=GRID, linewidth=0.8)
    ax1.set_axisbelow(True)

    fig.suptitle(title, fontsize=14, fontweight="bold", color=INK, y=1.02)
    fig.tight_layout()
    return _to_png(fig)
