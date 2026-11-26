"""
ETCCDA302: Design & Analysis of Algorithms — Capstone Assignment
Project: Mini-Courier Planner
Description: Integrated courier planning prototype combining Merge Sort,
             0/1 Knapsack (Dynamic Programming), Dijkstra's Shortest Path,
             and Nearest-Neighbor TSP Approximation with empirical benchmarking.

Usage:
    python mini_courier_planner.py                      # built-in Gurugram demo + benchmarks
    python mini_courier_planner.py --no-benchmark       # demo only
    python mini_courier_planner.py --parcels data/city2_parcels.csv \
        --roads data/city2_roads.csv --locations data/city2_locations.csv --capacity 20
"""

import argparse
import csv
import heapq
import os
import random
import time
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")  # Render charts to file without needing a display window
import matplotlib.pyplot as plt

# Average van speed used to convert route distance into arrival time (minutes)
VAN_SPEED_KMPH = 30.0

# =====================================================================
# PHASE 1: DATA STRUCTURES & PROBLEM DESIGN
# =====================================================================

@dataclass
class Parcel:
    parcel_id: str
    destination: int      # Target node ID in the graph (Hub = 0)
    weight: int           # Weight in kg (integer for DP table indexing)
    value: int            # Priority/profit score
    deadline: int         # Delivery deadline in minutes from dispatch

    @property
    def density(self) -> float:
        return round(self.value / self.weight, 2) if self.weight > 0 else 0.0


class DeliveryGraph:
    """Weighted undirected graph using an Adjacency List representation."""
    def __init__(self, num_nodes: int, node_names: Dict[int, str] = None):
        self.num_nodes = num_nodes
        self.adj: Dict[int, List[Tuple[int, float]]] = {i: [] for i in range(num_nodes)}
        self.node_names = node_names or {i: f"Loc_{i}" for i in range(num_nodes)}
        self.node_names.setdefault(0, "Central_Hub(0)")

    def add_road(self, u: int, v: int, distance: float):
        self.adj[u].append((v, distance))
        self.adj[v].append((u, distance))

    def display_graph(self):
        print("\n--- Customer Delivery Network (Adjacency List) ---")
        for u in range(self.num_nodes):
            edges = ", ".join([f"{self.node_names[v]} ({w} km)" for v, w in self.adj[u]])
            print(f"  [{u}] {self.node_names[u]:<18} -> {edges}")


# =====================================================================
# PHASE 1B: DATASETS (BUILT-IN SAMPLE + CSV LOADER FOR UNSEEN INPUTS)
# =====================================================================

def build_sample_dataset() -> Tuple[DeliveryGraph, List[Parcel], int]:
    """Built-in 7-location Gurugram network used for the demonstration trace.
    The same data is stored in data/sample_*.csv."""
    node_names = {
        0: "Central_Hub(0)",
        1: "Sector_14(1)",
        2: "Cyber_City(2)",
        3: "MG_Road(3)",
        4: "Golf_Course(4)",
        5: "Sohna_Road(5)",
        6: "Udyog_Vihar(6)",
    }
    graph = DeliveryGraph(num_nodes=7, node_names=node_names)
    roads = [
        (0, 1, 4.0), (0, 3, 6.5), (0, 5, 8.0),
        (1, 2, 5.0), (1, 6, 3.5),
        (2, 3, 2.5), (2, 6, 3.0),
        (3, 4, 4.0), (4, 5, 5.5), (3, 5, 7.0)
    ]
    for u, v, w in roads:
        graph.add_road(u, v, w)

    van_capacity = 15  # 15 kg max load for single trip
    parcels = [
        Parcel("P01", destination=2, weight=4, value=40, deadline=90),
        Parcel("P02", destination=5, weight=7, value=60, deadline=60),
        Parcel("P03", destination=1, weight=3, value=35, deadline=45),
        Parcel("P04", destination=4, weight=5, value=50, deadline=60),
        Parcel("P05", destination=6, weight=6, value=45, deadline=120),
        Parcel("P06", destination=3, weight=2, value=25, deadline=45),
        Parcel("P07", destination=4, weight=8, value=55, deadline=150),
    ]
    return graph, parcels, van_capacity


def load_dataset_from_csv(
    parcels_csv: str, roads_csv: str, locations_csv: Optional[str] = None
) -> Tuple[DeliveryGraph, List[Parcel]]:
    """
    Loads an external (possibly unseen) dataset.
      parcels_csv   : parcel_id,destination,weight,value,deadline
      roads_csv     : u,v,distance
      locations_csv : node_id,name   (optional; node 0 must be the hub)
    """
    with open(parcels_csv, newline="", encoding="utf-8") as f:
        parcels = [
            Parcel(row["parcel_id"].strip(), int(row["destination"]), int(row["weight"]),
                   int(row["value"]), int(row["deadline"]))
            for row in csv.DictReader(f)
        ]

    with open(roads_csv, newline="", encoding="utf-8") as f:
        roads = [(int(r["u"]), int(r["v"]), float(r["distance"])) for r in csv.DictReader(f)]

    node_names = None
    if locations_csv:
        with open(locations_csv, newline="", encoding="utf-8") as f:
            node_names = {int(r["node_id"]): r["name"].strip() for r in csv.DictReader(f)}

    # Number of nodes = largest node ID referenced anywhere + 1
    max_node = max([max(u, v) for u, v, _ in roads] + [p.destination for p in parcels] + [0])
    if node_names:
        max_node = max(max_node, max(node_names))
    num_nodes = max_node + 1
    if node_names:
        for i in range(num_nodes):
            node_names.setdefault(i, f"Loc_{i}")

    graph = DeliveryGraph(num_nodes=num_nodes, node_names=node_names)
    for u, v, w in roads:
        graph.add_road(u, v, w)
    return graph, parcels


# =====================================================================
# PHASE 2A: PACKAGE PRIORITIZATION (MERGE SORT)
# =====================================================================

def merge_sort_parcels(parcels: List[Parcel]) -> List[Parcel]:
    """
    Sorts parcels primarily by earliest deadline (ascending), and secondarily
    by priority value-to-weight density (descending) using Merge Sort.
    Merge Sort is chosen because it is stable and guarantees O(N log N)
    even in the worst case (Quick Sort can degrade to O(N^2)).
    Time Complexity: O(N log N) | Space Complexity: O(N)
    """
    if len(parcels) <= 1:
        return parcels

    mid = len(parcels) // 2
    left_half = merge_sort_parcels(parcels[:mid])
    right_half = merge_sort_parcels(parcels[mid:])

    return _merge(left_half, right_half)


def _merge(left: List[Parcel], right: List[Parcel]) -> List[Parcel]:
    merged = []
    i = j = 0

    while i < len(left) and j < len(right):
        # Primary key: smaller deadline first
        # Secondary key: higher value/weight density first
        # "<=" keeps equal keys in original order, which makes the sort stable
        if (left[i].deadline, -left[i].density) <= (right[j].deadline, -right[j].density):
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1

    merged.extend(left[i:])
    merged.extend(right[j:])
    return merged


# =====================================================================
# PHASE 2B: BOX FILLING (0/1 KNAPSACK DYNAMIC PROGRAMMING)
# =====================================================================

def knapsack_dp(parcels: List[Parcel], capacity: int) -> Tuple[int, List[Parcel], List[List[int]]]:
    """
    Solves the 0/1 Knapsack problem using Bottom-Up Dynamic Programming.
    Time Complexity: O(N * W) | Space Complexity: O(N * W)
    Returns: (max_priority_value, selected_parcels, dp_table)
    """
    n = len(parcels)
    # dp[i][w] stores max value using subset of first i parcels with capacity w
    dp = [[0 for _ in range(capacity + 1)] for _ in range(n + 1)]

    for i in range(1, n + 1):
        wt = parcels[i - 1].weight
        val = parcels[i - 1].value
        for w in range(capacity + 1):
            if wt <= w:
                dp[i][w] = max(dp[i - 1][w], val + dp[i - 1][w - wt])
            else:
                dp[i][w] = dp[i - 1][w]

    # Backtrack through the DP table to find the selected parcels
    selected_parcels = []
    w = capacity
    for i in range(n, 0, -1):
        if dp[i][w] != dp[i - 1][w]:
            selected_parcels.append(parcels[i - 1])
            w -= parcels[i - 1].weight

    selected_parcels.reverse()  # Maintain sorted deadline order
    return dp[n][capacity], selected_parcels, dp


def knapsack_dp_optimized(parcels: List[Parcel], capacity: int) -> int:
    """
    Phase 4 optimization: space-optimized 0/1 Knapsack using a single 1-D row.
    Iterating w from high to low ensures each parcel is used at most once.
    Time Complexity: O(N * W) | Space Complexity: O(W)
    Returns only the optimal value (the full table is needed for backtracking).
    """
    dp = [0] * (capacity + 1)
    for p in parcels:
        for w in range(capacity, p.weight - 1, -1):
            candidate = dp[w - p.weight] + p.value
            if candidate > dp[w]:
                dp[w] = candidate
    return dp[capacity]


# =====================================================================
# PHASE 3A: SHORTEST PATHS (DIJKSTRA'S ALGORITHM)
# =====================================================================

def dijkstra_shortest_paths(
    graph: DeliveryGraph, source: int
) -> Tuple[Dict[int, float], Dict[int, int]]:
    """
    Computes shortest path distances and parent pointers from `source` to all
    other vertices using a Min-Heap Priority Queue.
    Time Complexity: O((V + E) log V) | Space Complexity: O(V)
    """
    distances = {i: float("inf") for i in range(graph.num_nodes)}
    parent = {i: -1 for i in range(graph.num_nodes)}
    distances[source] = 0.0

    # Priority queue stores tuples of (current_distance, vertex)
    pq = [(0.0, source)]

    while pq:
        curr_dist, u = heapq.heappop(pq)

        # Skip stale heap entries
        if curr_dist > distances[u]:
            continue

        for v, weight in graph.adj[u]:
            new_dist = curr_dist + weight
            if new_dist < distances[v]:
                distances[v] = new_dist
                parent[v] = u
                heapq.heappush(pq, (new_dist, v))

    return distances, parent


def reconstruct_path(parent: Dict[int, int], target: int) -> List[int]:
    """Reconstructs the exact node-by-node shortest path using parent pointers."""
    path = []
    curr = target
    while curr != -1:
        path.append(curr)
        curr = parent[curr]
    return path[::-1]


# =====================================================================
# PHASE 3B: ROUTE PLANNING (NEAREST-NEIGHBOR TSP APPROXIMATION)
# =====================================================================

def tsp_nearest_neighbor(
    graph: DeliveryGraph, delivery_stops: List[int], start_hub: int = 0
) -> Tuple[List[int], List[int], float]:
    """
    Constructs an approximate Travelling Salesperson tour visiting all required
    `delivery_stops` starting and ending at `start_hub` using the Greedy
    Nearest-Neighbor Heuristic backed by Dijkstra's metric distances.
    Time Complexity: O(K * (V + E) log V + K^2) where K = number of unique stops.
    """
    unvisited = set(delivery_stops)
    unvisited.discard(start_hub)

    # Precompute shortest paths from the hub and every required stop
    relevant_nodes = {start_hub} | unvisited
    all_pairs_dist = {}
    all_pairs_parent = {}
    for node in relevant_nodes:
        dists, parents = dijkstra_shortest_paths(graph, node)
        all_pairs_dist[node] = dists
        all_pairs_parent[node] = parents

    tour_stops = [start_hub]
    detailed_road_path = [start_hub]
    total_distance = 0.0
    curr_node = start_hub

    while unvisited:
        # Greedily pick the nearest unvisited delivery stop
        # (ties broken by smaller node ID so the output is deterministic)
        nearest_stop = min(unvisited, key=lambda stop: (all_pairs_dist[curr_node][stop], stop))
        step_dist = all_pairs_dist[curr_node][nearest_stop]

        # Reconstruct intermediate road intersections between curr_node and nearest_stop
        sub_path = reconstruct_path(all_pairs_parent[curr_node], nearest_stop)
        detailed_road_path.extend(sub_path[1:])

        total_distance += step_dist
        tour_stops.append(nearest_stop)
        unvisited.remove(nearest_stop)
        curr_node = nearest_stop

    # Return trip to Central Hub
    return_dist = all_pairs_dist[curr_node][start_hub]
    return_sub_path = reconstruct_path(all_pairs_parent[curr_node], start_hub)
    detailed_road_path.extend(return_sub_path[1:])
    total_distance += return_dist
    tour_stops.append(start_hub)

    return tour_stops, detailed_road_path, round(total_distance, 2)


def compute_arrival_times(
    graph: DeliveryGraph, tour_stops: List[int], speed_kmph: float = VAN_SPEED_KMPH
) -> Dict[int, float]:
    """
    Converts the cumulative route distance into the arrival time (minutes after
    dispatch) at each delivery stop, so parcel deadlines can be verified.
    """
    arrival = {}
    km_so_far = 0.0
    for a, b in zip(tour_stops, tour_stops[1:-1]):  # skip the final return to hub
        dists, _ = dijkstra_shortest_paths(graph, a)
        km_so_far += dists[b]
        arrival[b] = round(km_so_far / speed_kmph * 60, 1)
    return arrival


# =====================================================================
# SAMPLE DEMONSTRATION (PHASES 1 - 3 OUTPUT TRACE)
# =====================================================================

def run_demonstration(graph: DeliveryGraph, raw_parcels: List[Parcel], van_capacity: int,
                      title: str = "Gurugram sample network"):
    node_names = graph.node_names
    print("=" * 72)
    print("         MINI-COURIER PLANNER — CAPSTONE DEMONSTRATION")
    print(f"         Dataset: {title}")
    print("=" * 72)

    graph.display_graph()

    # --- PHASE 2A: SORTING ---
    print("\n" + "=" * 72)
    print("PHASE 2A: PACKAGE PRIORITIZATION (MERGE SORT BY DEADLINE & DENSITY)")
    print("=" * 72)
    sorted_parcels = merge_sort_parcels(raw_parcels)
    print(f"{'ID':<6} {'Dest_Node':<18} {'Weight(kg)':<12} {'Value':<8} {'Deadline(m)':<13} {'Val/Wt'}")
    print("-" * 72)
    for p in sorted_parcels:
        print(f"{p.parcel_id:<6} {node_names[p.destination]:<18} {p.weight:<12} {p.value:<8} {p.deadline:<13} {p.density}")

    # --- PHASE 2B: 0/1 KNAPSACK DP ---
    print("\n" + "=" * 72)
    print(f"PHASE 2B: OPTIMAL BOX FILLING (0/1 KNAPSACK DP | VAN CAPACITY = {van_capacity} kg)")
    print("=" * 72)
    max_val, packed_parcels, dp_table = knapsack_dp(sorted_parcels, van_capacity)

    # Only print the full table when it is small enough to read
    if van_capacity <= 30 and len(sorted_parcels) <= 20:
        print(f"\nDP State Table (Rows = Parcels in Sorted Order, Columns = Capacity 0..{van_capacity} kg):")
        header = f"{'Parcel':<6} | " + " ".join([f"{w:>3}" for w in range(van_capacity + 1)])
        print(header)
        print("-" * len(header))
        for idx, row in enumerate(dp_table):
            label = "None" if idx == 0 else sorted_parcels[idx - 1].parcel_id
            print(f"{label:<6} | " + " ".join([f"{val:>3}" for val in row]))

    total_wt = sum(p.weight for p in packed_parcels)
    print(f"\n-> Optimal Priority Score Achieved : {max_val}")
    print(f"-> Total Packed Weight             : {total_wt} / {van_capacity} kg")
    print(f"-> Selected Parcels for Trip       : {[p.parcel_id for p in packed_parcels]}")
    left_behind = [p.parcel_id for p in sorted_parcels if p not in packed_parcels]
    print(f"-> Deferred to Next Trip           : {left_behind}")

    # --- PHASE 3A: DIJKSTRA'S SHORTEST PATHS FROM HUB ---
    print("\n" + "=" * 72)
    print("PHASE 3A: DIJKSTRA'S SHORTEST PATHS FROM CENTRAL HUB (NODE 0)")
    print("=" * 72)
    hub_dists, hub_parents = dijkstra_shortest_paths(graph, source=0)
    for target in range(1, graph.num_nodes):
        if hub_dists[target] == float("inf"):
            print(f"  To {node_names[target]:<16}: unreachable")
            continue
        path_nodes = reconstruct_path(hub_parents, target)
        path_str = " -> ".join([node_names[n] for n in path_nodes])
        print(f"  To {node_names[target]:<16}: {hub_dists[target]:>4.1f} km | Path: {path_str}")

    # --- PHASE 3B: NEAREST-NEIGHBOR TSP ROUTE ---
    print("\n" + "=" * 72)
    print("PHASE 3B: FINAL DELIVERY ROUTE (NEAREST-NEIGHBOR TSP APPROXIMATION)")
    print("=" * 72)
    target_stops = sorted({p.destination for p in packed_parcels})
    tour_stops, full_road_path, total_km = tsp_nearest_neighbor(graph, target_stops, start_hub=0)

    print(f"Required Customer Stops : {[node_names[s] for s in target_stops]}")
    print(f"Ordered Stop Sequence   : {' -> '.join([node_names[s] for s in tour_stops])}")
    print(f"Turn-by-Turn Road Route : {' -> '.join([node_names[s] for s in full_road_path])}")
    print(f"Total Route Distance    : {total_km:.2f} km")

    # --- DEADLINE VERIFICATION ---
    print(f"\nDeadline Check (van speed = {VAN_SPEED_KMPH:.0f} km/h):")
    arrival = compute_arrival_times(graph, tour_stops)
    print(f"  {'ID':<6} {'Stop':<18} {'Arrive(m)':>10} {'Deadline(m)':>12}  Status")
    late = 0
    for p in packed_parcels:
        t = arrival[p.destination]
        ok = t <= p.deadline
        late += 0 if ok else 1
        print(f"  {p.parcel_id:<6} {node_names[p.destination]:<18} {t:>10.1f} {p.deadline:>12}  {'ON TIME' if ok else 'LATE'}")
    print(f"  -> {len(packed_parcels) - late}/{len(packed_parcels)} packed parcels delivered on time")

    return {
        "sorted": sorted_parcels, "max_value": max_val, "packed": packed_parcels,
        "tour": tour_stops, "road_path": full_road_path, "total_km": total_km,
        "arrival": arrival,
    }


# =====================================================================
# PHASE 4: PERFORMANCE TESTING & MULTI-SCALE BENCHMARKING
# =====================================================================

def generate_synthetic_dataset(num_parcels: int, num_nodes: int, seed: int = 42):
    random.seed(seed)
    parcels = [
        Parcel(
            parcel_id=f"P{i:04d}",
            destination=random.randint(1, num_nodes - 1),
            weight=random.randint(1, 15),
            value=random.randint(10, 100),
            deadline=random.randint(30, 360),
        )
        for i in range(1, num_parcels + 1)
    ]

    graph = DeliveryGraph(num_nodes=num_nodes)
    # Ensure a connected graph via a spanning backbone + random shortcut edges
    for i in range(1, num_nodes):
        parent = random.randint(0, i - 1)
        dist = round(random.uniform(1.5, 12.0), 1)
        graph.add_road(parent, i, dist)

    extra_edges = num_nodes * 2
    for _ in range(extra_edges):
        u, v = random.sample(range(num_nodes), 2)
        graph.add_road(u, v, round(random.uniform(2.0, 20.0), 1))

    return parcels, graph


def _best_time_ms(fn: Callable, repeats: int = 3):
    """Runs fn() `repeats` times and returns (result, best_time_ms).
    Taking the minimum filters out noise from the OS and other programs."""
    best = float("inf")
    result = None
    for _ in range(repeats):
        t0 = time.perf_counter()
        result = fn()
        best = min(best, (time.perf_counter() - t0) * 1000)
    return result, best


def run_benchmarks(output_dir: str = "results"):
    print("\n" + "=" * 72)
    print("PHASE 4: PERFORMANCE TESTING across SMALL, MEDIUM, AND LARGE DATASETS")
    print("=" * 72)

    # Test configs: (Label, Num_Parcels N, Van_Capacity W, Graph_Nodes V)
    test_configs = [
        ("Small", 50,   100,  25),
        ("Medium", 250,  300,  75),
        ("Large", 600,  500,  150),
        ("X-Large", 1200, 800, 250),
    ]

    results = []
    print("(each step timed 3 times; best run reported)")
    print(f"{'Dataset':<8} | {'N':>5} {'W':>5} {'V':>4} {'K':>4} | {'MergeSort':>10} {'Knapsack':>10} {'Knap-1D':>10} {'Dijkstra':>10} {'NN-TSP':>10} | {'Total(ms)':>10}")
    print("-" * 105)

    for label, n, w, v in test_configs:
        parcels, graph = generate_synthetic_dataset(n, v)

        # 1. Merge Sort
        sorted_p, t_sort = _best_time_ms(lambda: merge_sort_parcels(parcels))
        # Correctness check against Python's built-in Timsort
        assert [p.parcel_id for p in sorted_p] == \
            [p.parcel_id for p in sorted(parcels, key=lambda p: (p.deadline, -p.density))]

        # 2. 0/1 Knapsack DP (full table + backtracking)
        (best_val, selected_p, _), t_knap = _best_time_ms(lambda: knapsack_dp(sorted_p, w))

        # 2b. Space-optimized 1-D knapsack (value only) — must agree with the 2-D version
        best_val_1d, t_knap1d = _best_time_ms(lambda: knapsack_dp_optimized(sorted_p, w))
        assert best_val == best_val_1d
        assert sum(p.weight for p in selected_p) <= w

        # 3. Single-Source Dijkstra from Hub
        _, t_dijk = _best_time_ms(lambda: dijkstra_shortest_paths(graph, source=0))

        # 4. Nearest-Neighbor TSP across selected stops
        stops = sorted({p.destination for p in selected_p})
        (tour, _, _), t_tsp = _best_time_ms(lambda: tsp_nearest_neighbor(graph, stops, start_hub=0))
        assert set(tour[1:-1]) == set(stops) and tour[0] == tour[-1] == 0

        total_ms = t_sort + t_knap + t_dijk + t_tsp
        results.append((label, n, w, v, len(stops), t_sort, t_knap, t_knap1d, t_dijk, t_tsp, total_ms))
        print(f"{label:<8} | {n:>5} {w:>5} {v:>4} {len(stops):>4} | {t_sort:>10.3f} {t_knap:>10.3f} {t_knap1d:>10.3f} {t_dijk:>10.3f} {t_tsp:>10.3f} | {total_ms:>10.3f}")

    print("\n[Correctness] Merge Sort == built-in sort, 2-D DP == 1-D DP, every tour visits all stops: PASSED")

    os.makedirs(output_dir, exist_ok=True)

    # Save raw numbers so the report table can be reproduced
    csv_path = os.path.join(output_dir, "benchmark_results.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["dataset", "N", "W", "V", "K_stops", "merge_sort_ms", "knapsack_2d_ms",
                         "knapsack_1d_ms", "dijkstra_ms", "nn_tsp_ms", "total_ms"])
        for r in results:
            writer.writerow([r[0], r[1], r[2], r[3], r[4]] + [f"{x:.3f}" for x in r[5:]])
    print(f"[Data Saved]  '{csv_path}'")

    # Runtime chart
    labels = [r[0] for r in results]
    plt.figure(figsize=(9, 5))
    plt.plot(labels, [r[5] for r in results], marker="o", label="Merge Sort O(N log N)")
    plt.plot(labels, [r[6] for r in results], marker="s", label="0/1 Knapsack DP O(N*W)")
    plt.plot(labels, [r[7] for r in results], marker="x", linestyle="--", label="Knapsack 1-D (optimized) O(N*W), O(W) space")
    plt.plot(labels, [r[8] for r in results], marker="^", label="Single Dijkstra O((V+E) log V)")
    plt.plot(labels, [r[9] for r in results], marker="d", label="Nearest-Neighbor TSP O(K*(V+E)log V + K²)")
    plt.title("Mini-Courier Planner: Algorithmic Runtime Scaling")
    plt.xlabel("Dataset Scale (Increasing N, W, V)")
    plt.ylabel("Execution Time (ms)")
    plt.grid(True, linestyle="--", alpha=0.6)
    plt.legend()
    plt.tight_layout()
    chart_path = os.path.join(output_dir, "runtime_comparison.png")
    plt.savefig(chart_path, dpi=150)
    plt.close()
    print(f"[Chart Saved] '{chart_path}' generated for report inclusion.")
    return results


# =====================================================================
# ENTRY POINT
# =====================================================================

def main():
    parser = argparse.ArgumentParser(description="Mini-Courier Planner (DAA Capstone)")
    parser.add_argument("--parcels", help="CSV of parcels: parcel_id,destination,weight,value,deadline")
    parser.add_argument("--roads", help="CSV of roads: u,v,distance")
    parser.add_argument("--locations", help="Optional CSV of location names: node_id,name")
    parser.add_argument("--capacity", type=int, default=15, help="Van capacity in kg (default 15)")
    parser.add_argument("--no-benchmark", action="store_true", help="Skip the Phase 4 benchmarks")
    parser.add_argument("--output-dir", default="results", help="Folder for chart and benchmark CSV")
    args = parser.parse_args()

    if args.parcels or args.roads:
        if not (args.parcels and args.roads):
            parser.error("--parcels and --roads must be given together")
        graph, parcels = load_dataset_from_csv(args.parcels, args.roads, args.locations)
        run_demonstration(graph, parcels, args.capacity, title=os.path.basename(args.parcels))
    else:
        graph, parcels, capacity = build_sample_dataset()
        run_demonstration(graph, parcels, capacity)

    if not args.no_benchmark:
        run_benchmarks(args.output_dir)


if __name__ == "__main__":
    main()
