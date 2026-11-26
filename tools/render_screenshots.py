"""
Renders saved terminal output traces (results/*.txt) as terminal-style PNG
images in screenshots/, so the report can include output evidence.
Usage: python tools/render_screenshots.py
"""

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")
SHOTS = os.path.join(ROOT, "screenshots")


def render(lines, title, out_path, command):
    lines = [f"> {command}", ""] + lines
    width = max(len(l) for l in lines)
    fig_w = max(8, width * 0.075)
    fig_h = max(2, len(lines) * 0.142 + 0.45)
    fig = plt.figure(figsize=(fig_w, fig_h), dpi=130)
    fig.patch.set_facecolor("#0c0c0c")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off()
    ax.set_facecolor("#0c0c0c")
    ax.text(0.01, 0.995, title, color="#9cdcfe", family="monospace", fontsize=9,
            va="top", ha="left", weight="bold", transform=ax.transAxes)
    ax.text(0.01, 0.995 - 0.3 / fig_h, "\n".join(lines), color="#d4d4d4", family="monospace",
            fontsize=8, va="top", ha="left", transform=ax.transAxes, linespacing=1.25)
    fig.savefig(out_path, facecolor=fig.get_facecolor(), bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)
    print(f"saved {os.path.relpath(out_path, ROOT)}")


def section(lines, start_marker, end_marker=None):
    """Returns the lines from the banner containing start_marker up to end_marker."""
    start = next(i for i, l in enumerate(lines) if start_marker in l) - 1
    end = len(lines)
    if end_marker:
        end = next(i for i, l in enumerate(lines) if end_marker in l and i > start + 1) - 1
    return lines[start:end]


def main():
    os.makedirs(SHOTS, exist_ok=True)
    demo_cmd = "python mini_courier_planner.py"
    demo = open(os.path.join(RESULTS, "sample_output.txt"), encoding="utf-8").read().splitlines()

    render(section(demo, "CAPSTONE DEMONSTRATION", "PHASE 2A"),
           "Phase 1 - Delivery network (adjacency list)", os.path.join(SHOTS, "01_graph.png"), demo_cmd)
    render(section(demo, "PHASE 2A", "PHASE 3A"),
           "Phase 2 - Merge Sort + 0/1 Knapsack DP", os.path.join(SHOTS, "02_sort_knapsack.png"), demo_cmd)
    render(section(demo, "PHASE 3A", "PHASE 4"),
           "Phase 3 - Dijkstra + Nearest-Neighbor TSP route", os.path.join(SHOTS, "03_dijkstra_tsp.png"), demo_cmd)
    render(section(demo, "PHASE 4"),
           "Phase 4 - Benchmarks", os.path.join(SHOTS, "04_benchmarks.png"), demo_cmd)

    city2 = open(os.path.join(RESULTS, "city2_output.txt"), encoding="utf-8").read().splitlines()
    render(section(city2, "PHASE 2B"),
           "Unseen dataset (city2, capacity 20 kg)", os.path.join(SHOTS, "05_unseen_dataset.png"),
           "python mini_courier_planner.py --parcels data/city2_parcels.csv --roads data/city2_roads.csv "
           "--locations data/city2_locations.csv --capacity 20 --no-benchmark")

    tests = open(os.path.join(RESULTS, "test_output.txt"), encoding="utf-8").read().splitlines()
    render(tests, "Correctness tests", os.path.join(SHOTS, "06_tests.png"),
           "python -m unittest discover -s tests -v")


if __name__ == "__main__":
    main()
