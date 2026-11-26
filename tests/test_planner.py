"""
Correctness tests for the Mini-Courier Planner.
Each algorithm is checked against an independent reference method:
  Merge Sort   -> Python's built-in sorted()
  Knapsack DP  -> brute force over every subset (small inputs)
  Dijkstra     -> Floyd-Warshall all-pairs shortest paths
  NN-TSP       -> tour validity + distance re-computed from Dijkstra
Run with:  python -m unittest discover -s tests -v
"""

import itertools
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from mini_courier_planner import (  # noqa: E402
    DeliveryGraph, Parcel, build_sample_dataset, compute_arrival_times,
    dijkstra_shortest_paths, generate_synthetic_dataset, knapsack_dp,
    knapsack_dp_optimized, load_dataset_from_csv, merge_sort_parcels,
    reconstruct_path, tsp_nearest_neighbor,
)

DATA = os.path.join(ROOT, "data")


def sort_key(p):
    return (p.deadline, -p.density)


def brute_force_knapsack(parcels, capacity):
    best = 0
    for r in range(len(parcels) + 1):
        for combo in itertools.combinations(parcels, r):
            if sum(p.weight for p in combo) <= capacity:
                best = max(best, sum(p.value for p in combo))
    return best


def floyd_warshall(graph):
    n = graph.num_nodes
    d = [[float("inf")] * n for _ in range(n)]
    for i in range(n):
        d[i][i] = 0.0
        for v, w in graph.adj[i]:
            d[i][v] = min(d[i][v], w)
    for k in range(n):
        for i in range(n):
            for j in range(n):
                if d[i][k] + d[k][j] < d[i][j]:
                    d[i][j] = d[i][k] + d[k][j]
    return d


class TestMergeSort(unittest.TestCase):
    def test_matches_builtin_sort(self):
        for seed in range(10):
            parcels, _ = generate_synthetic_dataset(200, 20, seed=seed)
            expected = [p.parcel_id for p in sorted(parcels, key=sort_key)]
            self.assertEqual([p.parcel_id for p in merge_sort_parcels(parcels)], expected)

    def test_edge_cases(self):
        self.assertEqual(merge_sort_parcels([]), [])
        one = [Parcel("A", 1, 1, 1, 1)]
        self.assertEqual(merge_sort_parcels(one), one)

    def test_sample_order(self):
        _, parcels, _ = build_sample_dataset()
        order = [p.parcel_id for p in merge_sort_parcels(parcels)]
        self.assertEqual(order, ["P06", "P03", "P04", "P02", "P01", "P05", "P07"])


class TestKnapsack(unittest.TestCase):
    def test_matches_brute_force(self):
        rng = random.Random(7)
        for _ in range(40):
            n = rng.randint(0, 10)
            parcels = [Parcel(f"X{i}", 1, rng.randint(1, 10), rng.randint(1, 50), 60) for i in range(n)]
            cap = rng.randint(0, 30)
            value, chosen, _ = knapsack_dp(parcels, cap)
            self.assertEqual(value, brute_force_knapsack(parcels, cap))
            self.assertEqual(sum(p.value for p in chosen), value)          # backtracking is consistent
            self.assertLessEqual(sum(p.weight for p in chosen), cap)       # capacity respected
            self.assertEqual(knapsack_dp_optimized(parcels, cap), value)   # 1-D version agrees

    def test_sample_result(self):
        graph, parcels, cap = build_sample_dataset()
        value, chosen, _ = knapsack_dp(merge_sort_parcels(parcels), cap)
        self.assertEqual(value, 150)
        self.assertEqual([p.parcel_id for p in chosen], ["P06", "P03", "P04", "P01"])

    def test_nothing_fits(self):
        value, chosen, _ = knapsack_dp([Parcel("H", 1, 50, 99, 10)], 10)
        self.assertEqual((value, chosen), (0, []))


class TestDijkstra(unittest.TestCase):
    def test_matches_floyd_warshall(self):
        for seed in range(5):
            _, graph = generate_synthetic_dataset(10, 30, seed=seed)
            fw = floyd_warshall(graph)
            for src in range(graph.num_nodes):
                dist, parent = dijkstra_shortest_paths(graph, src)
                for t in range(graph.num_nodes):
                    self.assertAlmostEqual(dist[t], fw[src][t], places=6)
                    # The reconstructed path must actually have that length
                    path = reconstruct_path(parent, t)
                    self.assertEqual(path[0], src)
                    length = sum(min(w for v, w in graph.adj[a] if v == b) for a, b in zip(path, path[1:]))
                    self.assertAlmostEqual(length, dist[t], places=6)

    def test_sample_distances(self):
        graph, _, _ = build_sample_dataset()
        dist, _ = dijkstra_shortest_paths(graph, 0)
        self.assertEqual([dist[i] for i in range(7)], [0.0, 4.0, 9.0, 6.5, 10.5, 8.0, 7.5])

    def test_unreachable_node(self):
        g = DeliveryGraph(3)
        g.add_road(0, 1, 2.0)
        dist, _ = dijkstra_shortest_paths(g, 0)
        self.assertEqual(dist[2], float("inf"))


class TestNearestNeighborTSP(unittest.TestCase):
    def test_tour_is_valid_and_distance_consistent(self):
        for seed in range(5):
            parcels, graph = generate_synthetic_dataset(40, 30, seed=seed)
            stops = sorted({p.destination for p in parcels[:10]})
            tour, road_path, total = tsp_nearest_neighbor(graph, stops, 0)
            self.assertEqual(tour[0], 0)
            self.assertEqual(tour[-1], 0)
            self.assertEqual(sorted(tour[1:-1]), stops)                     # every stop exactly once
            recomputed = sum(dijkstra_shortest_paths(graph, a)[0][b] for a, b in zip(tour, tour[1:]))
            self.assertAlmostEqual(total, round(recomputed, 2), places=2)
            for a, b in zip(road_path, road_path[1:]):                      # road path uses real roads
                self.assertIn(b, [v for v, _ in graph.adj[a]])

    def test_sample_route(self):
        graph, _, _ = build_sample_dataset()
        tour, _, total = tsp_nearest_neighbor(graph, [1, 2, 3, 4], 0)
        self.assertEqual(tour, [0, 1, 2, 3, 4, 0])
        self.assertEqual(total, 26.0)

    def test_arrival_times(self):
        graph, _, _ = build_sample_dataset()
        arrival = compute_arrival_times(graph, [0, 1, 2, 3, 4, 0], speed_kmph=30)
        self.assertEqual(arrival, {1: 8.0, 2: 18.0, 3: 23.0, 4: 31.0})


class TestCsvLoader(unittest.TestCase):
    def test_sample_csv_matches_builtin(self):
        g_csv, p_csv = load_dataset_from_csv(
            os.path.join(DATA, "sample_parcels.csv"),
            os.path.join(DATA, "sample_roads.csv"),
            os.path.join(DATA, "sample_locations.csv"),
        )
        g_built, p_built, _ = build_sample_dataset()
        self.assertEqual(p_csv, p_built)
        self.assertEqual(g_csv.adj, g_built.adj)
        self.assertEqual(g_csv.node_names, g_built.node_names)


if __name__ == "__main__":
    unittest.main(verbosity=2)
