"""
Draws the Phase 1 design diagram (how the four algorithms feed each other)
to docs/design_flow.png.
Usage: python tools/draw_design.py
"""

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "design_flow.png")

# (x, y, title, detail, colour)
BOXES = [
    (0.10, 0.72, "Input", "Parcels (id, destination,\nweight, value, deadline)\n+ road graph + capacity W", "#e8eef7"),
    (0.37, 0.72, "1. Merge Sort", "Order by deadline ↑,\nthen value/weight ↓\nO(N log N)", "#dbeafe"),
    (0.64, 0.72, "2. 0/1 Knapsack DP", "Best parcel set that\nfits the van (≤ W kg)\nO(N·W)", "#dcfce7"),
    (0.91, 0.72, "Packing plan", "Selected parcels\n+ deferred parcels", "#f3f4f6"),
    (0.91, 0.25, "3. Dijkstra", "Shortest road distance\nbetween hub and stops\nO((V+E) log V) each", "#fef3c7"),
    (0.64, 0.25, "4. Nearest-Neighbor TSP", "Visit closest unvisited\nstop next, return to hub\nO(K·(V+E) log V + K²)", "#fce7f3"),
    (0.37, 0.25, "Deadline check", "Arrival time = km / speed\ncompared to each deadline", "#ede9fe"),
    (0.10, 0.25, "Output", "Stop order, road route,\ntotal km, on-time report", "#e8eef7"),
]

W, H = 0.22, 0.30


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    fig, ax = plt.subplots(figsize=(12, 5.2), dpi=150)
    ax.set_xlim(-0.03, 1.05)
    ax.set_ylim(0, 1)
    ax.axis("off")

    centers = []
    for x, y, title, detail, colour in BOXES:
        ax.add_patch(FancyBboxPatch((x - W / 2, y - H / 2), W, H, boxstyle="round,pad=0.01",
                                    facecolor=colour, edgecolor="#374151", linewidth=1.2))
        ax.text(x, y + 0.09, title, ha="center", va="center", fontsize=11, weight="bold")
        ax.text(x, y - 0.03, detail, ha="center", va="center", fontsize=8.5)
        centers.append((x, y))

    def arrow(a, b, label=None):
        (x1, y1), (x2, y2) = centers[a], centers[b]
        if y1 == y2:
            sx = 1 if x2 > x1 else -1
            start, end = (x1 + sx * W / 2, y1), (x2 - sx * W / 2, y2)
        else:
            start, end = (x1, y1 - H / 2), (x2, y2 + H / 2)
        ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=14,
                                     color="#374151", linewidth=1.3))
        if label:
            ax.text((start[0] + end[0]) / 2 - 0.01, (start[1] + end[1]) / 2, label, ha="right",
                    fontsize=8, style="italic", va="center")

    for a, b in [(0, 1), (1, 2), (2, 3)]:
        arrow(a, b)
    arrow(3, 4, "unique destinations")
    for a, b in [(4, 5), (5, 6), (6, 7)]:
        arrow(a, b)

    ax.set_title("Mini-Courier Planner — how the algorithms work together", fontsize=13, weight="bold")
    fig.savefig(OUT, bbox_inches="tight")
    print(f"saved {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()
