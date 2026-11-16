"""
ETCCDA302: Design & Analysis of Algorithms — Capstone Assignment
Project: Mini-Courier Planner
Description: Integrated courier planning prototype combining Merge Sort,
             0/1 Knapsack (Dynamic Programming), Dijkstra's Shortest Path,
             and Nearest-Neighbor TSP Approximation with empirical benchmarking.
"""

import heapq
import random
import time
from dataclasses import dataclass
from typing import Dict, List, Tuple

# Optional matplotlib import for generating the Phase 4 runtime chart image
try:
    import matplotlib.pyplot as plt
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False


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
        self.node_names[0] = "Central_Hub(0)"

    def add_road(self, u: int, v: int, distance: float):
        self.adj[u].append((v, distance))
        self.adj[v].append((u, distance))

    def display_graph(self):
        print("\n--- Customer Delivery Network (Adjacency List) ---")
        for u in range(self.num_nodes):
            edges = ", ".join([f"{self.node_names[v]} ({w} km)" for v, w in self.adj[u]])
            print(f"  [{u}] {self.node_names[u]:<18} -> {edges}")


# =====================================================================
# PHASE 2A: PACKAGE PRIORITIZATION (MERGE SORT)
# =====================================================================

def merge_sort_parcels(parcels: List[Parcel]) -> List[Parcel]:
    """
    Sorts parcels primarily by earliest deadline (ascending), and secondarily
    by priority value-to-weight density (descending) using Merge Sort.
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
        nearest_stop = min(unvisited, key=lambda stop: all_pairs_dist[curr_node][stop])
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


# =====================================================================
# SAMPLE DEMONSTRATION (PHASES 1 - 3 OUTPUT TRACE)
# =====================================================================

def run_demonstration():
    print("=" * 72)
    print("         MINI-COURIER PLANNER — CAPSTONE DEMONSTRATION")
    print("=" * 72)

    # 1. Build Sample Delivery Network (7 Locations in Gurugram)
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

    graph.display_graph()

    # 2. Define Incoming Parcels & Van Capacity
    van_capacity = 15  # 15 kg max load for single trip
    raw_parcels = [
        Parcel("P01", destination=2, weight=4, value=40, deadline=90),
        Parcel("P02", destination=5, weight=7, value=60, deadline=60),
        Parcel("P03", destination=1, weight=3, value=35, deadline=45),
        Parcel("P04", destination=4, weight=5, value=50, deadline=60),
        Parcel("P05", destination=6, weight=6, value=45, deadline=120),
        Parcel("P06", destination=3, weight=2, value=25, deadline=45),
        Parcel("P07", destination=4, weight=8, value=55, deadline=150),
    ]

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

    print("\nDP State Table (Rows = Parcels in Sorted Order, Columns = Capacity 0..15 kg):")
    header = "Parcel | " + " ".join([f"{w:>3}" for w in range(van_capacity + 1)])
    print(header)
    print("-" * len(header))
    for idx, row in enumerate(dp_table):
        label = "None  " if idx == 0 else f"{sorted_parcels[idx-1].parcel_id}    "
        print(f"{label} | " + " ".join([f"{val:>3}" for val in row]))

    total_wt = sum(p.weight for p in packed_parcels)
    print(f"\n-> Optimal Priority Score Achieved : {max_val}")
    print(f"-> Total Packed Weight             : {total_wt} / {van_capacity} kg")
    print(f"-> Selected Parcels for Trip       : {[p.parcel_id for p in packed_parcels]}")

    # --- PHASE 3A: DIJKSTRA'S SHORTEST PATHS FROM HUB ---
    print("\n" + "=" * 72)
    print("PHASE 3A: DIJKSTRA'S SHORTEST PATHS FROM CENTRAL HUB (NODE 0)")
    print("=" * 72)
    hub_dists, hub_parents = dijkstra_shortest_paths(graph, source=0)
    for target in range(1, graph.num_nodes):
        path_nodes = reconstruct_path(hub_parents, target)
        path_str = " -> ".join([node_names[n] for n in path_nodes])
        print(f"  To {node_names[target]:<16}: {hub_dists[target]:>4.1f} km | Path: {path_str}")

    # --- PHASE 3B: NEAREST-NEIGHBOR TSP ROUTE ---
    print("\n" + "=" * 72)
    print("PHASE 3B: FINAL DELIVERY ROUTE (NEAREST-NEIGHBOR TSP APPROXIMATION)")
    print("=" * 72)
    target_stops = list({p.destination for p in packed_parcels})
    tour_stops, full_road_path, total_km = tsp_nearest_neighbor(graph, target_stops, start_hub=0)

    print(f"Required Customer Stops : {[node_names[s] for s in target_stops]}")
    print(f"Ordered Stop Sequence   : {' -> '.join([node_names[s] for s in tour_stops])}")
    print(f"Turn-by-Turn Road Route : {' -> '.join([node_names[s] for s in full_road_path])}")
    print(f"Total Route Distance    : {total_km:.2f} km")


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


def run_benchmarks():
    print("\n" + "=" * 72)
    print("PHASE 4: PERFORMANCE TESTING across SMALL, MEDIUM, AND LARGE DATASETS")
    print("=" * 72)

    # Test configs: (Label, Num_Parcels N, Van_Capacity W, Graph_Nodes V)
    test_configs = [
        ("Small ", 50,   100,  25),
        ("Medium", 250,  300,  75),
        ("Large ", 600,  500,  150),
        ("X-Large", 1200, 800, 250),
    ]

    results = []
    print(f"{'Dataset':<8} | {'N':>5} {'W':>5} {'V':>4} | {'MergeSort(ms)':>13} {'Knapsack(ms)':>13} {'Dijkstra(ms)':>13} {'TSP_Route(ms)':>13} | {'Total(ms)':>10}")
    print("-" * 98)

    for label, n, w, v in test_configs:
        parcels, graph = generate_synthetic_dataset(n, v)

        # 1. Benchmark Merge Sort
        t0 = time.perf_counter()
        sorted_p = merge_sort_parcels(parcels)
        t_sort = (time.perf_counter() - t0) * 1000

        # 2. Benchmark 0/1 Knapsack DP
        t0 = time.perf_counter()
        _, selected_p, _ = knapsack_dp(sorted_p, w)
        t_knap = (time.perf_counter() - t0) * 1000

        # 3. Benchmark Single-Source Dijkstra from Hub
        t0 = time.perf_counter()
        dijkstra_shortest_paths(graph, source=0)
        t_dijk = (time.perf_counter() - t0) * 1000

        # 4. Benchmark Nearest-Neighbor TSP across selected stops
        stops = list({p.destination for p in selected_p})
        t0 = time.perf_counter()
        tsp_nearest_neighbor(graph, stops, start_hub=0)
        t_tsp = (time.perf_counter() - t0) * 1000

        total_ms = t_sort + t_knap + t_dijk + t_tsp
        results.append((label.strip(), n, t_sort, t_knap, t_dijk, t_tsp))
        print(f"{label:<8} | {n:>5} {w:>5} {v:>4} | {t_sort:>13.3f} {t_knap:>13.3f} {t_dijk:>13.3f} {t_tsp:>13.3f} | {total_ms:>10.3f}")

    # Generate visual matplotlib chart if installed
    if HAS_MATPLOTLIB:
        labels = [r[0] for r in results]
        sort_times = [r[2] for r in results]
        knap_times = [r[3] for r in results]
        dijk_times = [r[4] for r in results]
        tsp_times = [r[5] for r in results]

        plt.figure(figsize=(9, 5))
        plt.plot(labels, sort_times, marker="o", label="Merge Sort O(N log N)")
        plt.plot(labels, knap_times, marker="s", label="0/1 Knapsack DP O(N*W)")
        plt.plot(labels, dijk_times, marker="^", label="Single Dijkstra O((V+E) log V)")
        plt.plot(labels, tsp_times, marker="d", label="Nearest-Neighbor TSP O(K*(V+E)log V + K²)")
        plt.title("Mini-Courier Planner: Algorithmic Runtime Scaling")
        plt.xlabel("Dataset Scale (Increasing N, W, V)")
        plt.ylabel("Execution Time (ms)")
        plt.grid(True, linestyle="--", alpha=0.6)
        plt.legend()
        plt.tight_layout()
        plt.savefig("runtime_comparison.png", dpi=150)
        print("\n[Chart Saved] 'runtime_comparison.png' generated for report inclusion.")


if __name__ == "__main__":
    run_demonstration()
    run_benchmarks()