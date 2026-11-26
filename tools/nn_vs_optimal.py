"""
Measures how far the Nearest-Neighbor TSP route is from the true optimum by
brute-forcing every stop order (only feasible for small K).
Usage: python tools/nn_vs_optimal.py
"""

import itertools
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mini_courier_planner import (  # noqa: E402
    build_sample_dataset, dijkstra_shortest_paths, generate_synthetic_dataset,
    load_dataset_from_csv, tsp_nearest_neighbor,
)


def optimal_tour_length(graph, stops):
    """Exact TSP by trying all K! orders — O(K! * K)."""
    d = {s: dijkstra_shortest_paths(graph, s)[0] for s in [0] + list(stops)}
    return min(sum(d[a][b] for a, b in zip((0,) + p, p + (0,)))
               for p in itertools.permutations(stops))


def main():
    graph, _, _ = build_sample_dataset()
    stops = [1, 2, 3, 4]
    print(f"Sample dataset : NN = {tsp_nearest_neighbor(graph, stops)[2]} km, optimal = {optimal_tour_length(graph, stops)} km")

    data = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
    graph, _ = load_dataset_from_csv(os.path.join(data, "city2_parcels.csv"),
                                     os.path.join(data, "city2_roads.csv"))
    stops = [5, 7, 8]
    print(f"City2 dataset  : NN = {tsp_nearest_neighbor(graph, stops)[2]} km, optimal = {optimal_tour_length(graph, stops)} km")

    ratios = []
    for seed in range(30):
        parcels, graph = generate_synthetic_dataset(30, 40, seed=seed)
        stops = sorted({p.destination for p in parcels[:7]})
        nn = tsp_nearest_neighbor(graph, stops)[2]
        ratios.append(nn / optimal_tour_length(graph, stops))
    print(f"30 random cases (<= 7 stops): mean NN/optimal = {statistics.mean(ratios):.3f}, "
          f"worst = {max(ratios):.3f}, NN optimal in {sum(abs(r - 1) < 1e-9 for r in ratios)}/30")


if __name__ == "__main__":
    main()
