"""Concept diagrams (not data plots) for the slide deck: two_levers (the rebuild and lockout attacks) and spam_prep.

Writes report/figures/slides/{two_levers,spam_prep}.png. Numbers follow report/ethresearch_post.md.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "report" / "figures" / "slides"

BLUE, ORANGE, GREEN = "#257de0", "#f47230", "#00b894"
DARK, GREY, LIGHT = "#191919", "#666666", "#bbbbbb"
FS = 16  # base font size
plt.rcParams.update({"font.size": FS})


def box(ax, x, y, w, h, color, alpha=1.0, ec="white", lw=1.5, hatch=None):
    ax.add_patch(Rectangle((x, y), w, h, facecolor=color, alpha=alpha, edgecolor=ec, lw=lw, hatch=hatch))


def arrow(ax, xy, xytext, color=DARK, lw=2.0, style="-|>"):
    ax.annotate("", xy=xy, xytext=xytext, arrowprops=dict(arrowstyle=style, color=color, lw=lw, mutation_scale=18))


def save(fig, name: str) -> None:
    fig.savefig(OUT / name, dpi=200)
    plt.close(fig)


# ---------------------------------------------------------------- 1. two levers
def two_levers() -> None:
    fig, (axq, axp) = plt.subplots(1, 2, figsize=(12, 5.5), gridspec_kw=dict(wspace=0.12))

    # left: spam ahead in a FIFO queue
    ax = axq
    ax.set(xlim=(0, 10), ylim=(0, 10))
    ax.axis("off")
    ax.set_title("Rebuild: spam ahead in the queue", fontsize=19, fontweight="bold", color=DARK, pad=12)
    w, h, y0, x0 = 0.62, 1.4, 4.6, 2.2
    n_spam = 9
    for i in range(n_spam):
        box(ax, x0 + i * w, y0, w, h, ORANGE)
    box(ax, x0 + n_spam * w, y0, w, h, BLUE)
    x_end = x0 + (n_spam + 1) * w
    # queue head: processed out to the left
    arrow(ax, (0.25, y0 + h / 2), (x0 - 0.1, y0 + h / 2), lw=3)
    ax.text(1.15, y0 + h + 0.35, "head", ha="center", fontsize=FS, color=GREY)
    ax.text(1.15, y0 - 0.45, "1,024\nper block", ha="center", va="top", fontsize=FS, color=DARK, fontweight="bold")
    # new requests join at the tail
    arrow(ax, (x_end + 0.1, y0 + h / 2), (x_end + 1.1, y0 + h / 2), color=GREY)
    ax.text(x_end + 0.6, y0 + h + 0.35, "tail", ha="center", fontsize=FS, color=GREY)
    # labels
    ax.annotate("", xy=(x0, y0 + h + 0.25), xytext=(x0 + n_spam * w, y0 + h + 0.25),
                arrowprops=dict(arrowstyle="-", color=ORANGE, lw=2))
    ax.text(x0 + n_spam * w / 2, y0 + h + 0.45, "attacker spam", ha="center", fontsize=FS, color=ORANGE, fontweight="bold")
    ax.text(x0 + (n_spam + 0.5) * w, y0 - 0.3, "honest\nvalidator", ha="center", va="top", fontsize=FS, color=BLUE, fontweight="bold")
    ax.text(5, 1.75, "waits for all the spam\nahead of it to drain", ha="center", fontsize=FS + 1, color=DARK)
    ax.text(5, 0.1, "spam at the gas target:\nbase fee stays flat", ha="center", fontsize=FS, color=GREY)

    # right: priced out
    ax = axp
    t = np.linspace(0, 10, 500)
    t_up, t_end = 2.5, 7.0
    base = 1.0 + 3.2 * (1 - np.exp(-(t - t_up) * 3)) * (t >= t_up)
    fall = (t > t_end) * (4.2 - 1.0) * (1 - np.exp(-(t - t_end) * 1.6))
    fee = np.where(t > t_end, base - fall, base)
    C_H = 2.8
    ax.fill_between(t, C_H, fee, where=fee > C_H, color=ORANGE, alpha=0.15, lw=0)
    ax.plot(t, fee, color=ORANGE, lw=3.5)
    ax.axhline(C_H, color=BLUE, lw=2.5, ls="--")
    ax.text(0.15, C_H + 0.15, "validator's limit $C_H$", fontsize=FS, color=BLUE, va="bottom")
    ax.text(0.15, 1.15, "base fee", fontsize=FS, color=ORANGE, va="bottom", fontweight="bold")
    ax.text((t_up + t_end) / 2, 4.4, "gas + fee > $C_H$:\nvalidator waits", ha="center", va="bottom", fontsize=FS, color=DARK)
    ax.axvline(t_end, color=GREY, lw=1.2, ls=":")
    ax.text(t_end + 0.1, 4.95, "attack ends", fontsize=FS, color=GREY, va="top")
    # validator registers once the base fee is back below C_H
    t_ok = t[(t > t_end) & (fee < C_H)][0]
    ax.plot(t_ok + 0.25, 0.55, "o", color=BLUE, ms=11, clip_on=False)
    ax.text(t_ok + 0.6, 0.55, "registers ✓", fontsize=FS, color=BLUE, va="center")
    ax.set(xlim=(0, 10), ylim=(0, 5.6))
    ax.set_xticks([]), ax.set_yticks([])
    ax.set_xlabel("time", fontsize=FS, color=GREY)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_title("Lockout: price out", fontsize=19, fontweight="bold", color=DARK, pad=12)
    fig.subplots_adjust(left=0.02, right=0.98, top=0.9, bottom=0.08)
    save(fig, "two_levers.png")


# ---------------------------------------------------------------- 2. the spam playbook
def spam_prep() -> None:
    fig, ax = plt.subplots(figsize=(12, 5.5))
    ax.set(xlim=(0, 12), ylim=(0, 10))
    ax.axis("off")

    # timeline
    xD, xA, xM, yT = 1.0, 4.2, 11.0, 8.3
    ax.plot([xD, xM], [yT, yT], color="#999999", lw=2)
    for x, lab in ((xD, "deployment"), (xA, "activation"), (xM, "deadline")):
        ax.plot([x, x], [yT - 0.18, yT + 0.18], color=DARK, lw=2)
        ax.text(x, yT + 0.35, lab, ha="center", va="bottom", fontsize=FS, fontweight="bold", color=DARK)
    spans = [(xD, xA - 0.1, "1  Prepare", ORANGE), (xA + 0.1, 7.9, "2  Wait", GREY), (8.1, xM, "3  Attack", ORANGE)]
    for a, b, lab, c in spans:
        ax.add_patch(FancyBboxPatch((a, yT - 0.95), b - a, 0.6, boxstyle="round,pad=0,rounding_size=0.15", fc=c, alpha=0.15, ec="none"))
        ax.text((a + b) / 2, yT - 0.65, lab, ha="center", va="center", fontsize=17, fontweight="bold", color=DARK)

    # storage slots below each phase
    n, w, h, yS = 6, 0.45, 0.75, 4.9

    def slots(x0, face, alpha=1.0, ec="white", hatch=None):
        for i in range(n):
            box(ax, x0 + i * w, yS, w, h, face, alpha=alpha, ec=ec, lw=1.5, hatch=hatch)
        for i in (0, n - 1):
            ax.text(x0 + (i + 0.5) * w, yS - 0.12, str(i) if i == 0 else "…", ha="center", va="top", fontsize=15, color=GREY)

    # 1 prepare: new records
    x1 = 1.1
    slots(x1, ORANGE)
    ax.text(x1 + n * w + 0.15, yS + h / 2, "new", fontsize=15, color=ORANGE, va="center", fontweight="bold")
    ax.text(x1 + n * w / 2, 3.65, "~130k gas each (new storage)\nat 0.016 gwei:", ha="center", va="top", fontsize=15, color=DARK)
    ax.text(x1 + n * w / 2, 1.85, "~80M records in 30 days\n≈ 11 days of drain", ha="center", va="top", fontsize=15, color=DARK, fontweight="bold")

    # 2 wait: drained and discarded, records stay; positions restart at 0
    x2 = 4.75
    slots(x2, ORANGE, alpha=0.3)
    ax.annotate("", xy=(x2 + 0.25, yS + h + 0.1), xytext=(x2 + n * w - 0.25, yS + h + 0.1),
                arrowprops=dict(arrowstyle="-|>", color=GREY, lw=2, connectionstyle="arc3,rad=0.45", mutation_scale=18))
    ax.text(x2 + n * w / 2, 3.65, "drained and discarded,\nbut still in storage", ha="center", va="top", fontsize=15, color=DARK)

    ax.text(x2 + n * w / 2, 1.85, "queue empties:\npositions restart at 0", ha="center", va="top", fontsize=15, color=DARK, fontweight="bold")

    # 3 attack: rewrite own identical records
    x3 = 8.25
    slots(x3, "white", ec=ORANGE, hatch=None)
    for i in range(n):
        box(ax, x3 + i * w + 0.06, yS + 0.06, w - 0.12, h - 0.12, ORANGE, ec="none")
    ax.text(x3 + n * w / 2, 3.65, "rewrite own records:\n~22k gas, not ~130k", ha="center", va="top", fontsize=15, color=DARK)
    ax.text(x3 + n * w / 2, 1.85, ">4× the drain per block\nat the gas target", ha="center", va="top", fontsize=15, color=DARK, fontweight="bold")

    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)
    save(fig, "spam_prep.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    two_levers()
    spam_prep()
