# Mini-Courier Planner — Capstone Report

**Course:** Design & Analysis of Algorithms (ETCCDA302)
**Programme:** B.Tech CSE, K.R. Mangalam University
**Faculty:** Dr. Shweta Agarwal
**Student name:** ____________________
**Roll number:** ____________________
**Repository:** https://github.com/shourya0pratap/DAA_Capstone

## 1. Introduction

A courier van leaves a central hub with limited space. It has more parcels waiting than it can carry, each parcel has a deadline, and the drivers need a short route that covers every stop. This project builds a prototype that solves this in four steps, each using an algorithm from the lab assessments:

1. **Merge Sort** puts parcels in priority order.
2. **0/1 Knapsack (Dynamic Programming)** picks the most valuable set of parcels that fits in the van.
3. **Dijkstra's Algorithm** finds the shortest road distance between locations.
4. **Nearest-Neighbor TSP approximation** orders the stops into one round trip from the hub.

The program also checks every packed parcel against its deadline, and measures how each step's running time grows as the input gets larger.

## 2. Phase 1 — Problem Design and Planning

### 2.1 Data design

Each parcel has five attributes:

| Attribute | Type | Meaning |
|---|---|---|
| parcel_id | text | Unique label, e.g. P01 |
| destination | integer | Graph node the parcel goes to (node 0 is the hub) |
| weight | integer (kg) | Space it uses in the van. An integer so it can index the DP table |
| value | integer | Priority score: how important the delivery is |
| deadline | integer (minutes) | Latest acceptable arrival time after the van leaves |

A derived attribute, **density = value / weight**, is used to break ties when sorting.

**Delivery points and graph format.** Locations are the nodes of a weighted, undirected graph. Node 0 is always the hub. Roads are the edges, and each edge weight is the road length in km. The graph is stored as an **adjacency list** (`Dict[node, List[(neighbour, km)]]`), because road networks are sparse (E is about 3V here). An adjacency list uses O(V + E) memory, where an adjacency matrix would need O(V²), and it lets Dijkstra visit only the roads that actually exist.

Datasets can be built into the program or loaded from CSV files (see `data/`):

- `*_parcels.csv`: `parcel_id,destination,weight,value,deadline`
- `*_roads.csv`: `u,v,distance`
- `*_locations.csv`: `node_id,name`

### 2.2 Algorithm selection

| Task | Algorithm | Why this one |
|---|---|---|
| Prioritise parcels | Merge Sort | Guaranteed O(N log N) even in the worst case, unlike Quick Sort's O(N²). It is also stable, so parcels with equal keys keep their input order and the output is predictable. |
| Choose parcels for one trip | 0/1 Knapsack DP | Each parcel is either taken whole or left behind, so the greedy fractional method does not apply. DP gives the exact optimum in O(N·W). |
| Road distance between two places | Dijkstra (binary heap) | All road lengths are non-negative, so Dijkstra is correct. At O((V+E) log V) it is faster than Bellman-Ford's O(V·E) on sparse graphs. |
| Order the stops | Nearest-Neighbor TSP | Exact TSP is NP-hard and takes O(K!) time by brute force. Nearest-neighbour builds a good route in polynomial time. |

### 2.3 How the parts work together

![Design flow](docs/design_flow.png)

1. Sort all waiting parcels by **deadline (earliest first)**, then by **density (highest first)**.
2. Run the knapsack DP on the sorted list with the van's capacity W. The result is the **packing plan**: parcels loaded now and parcels deferred to the next trip.
3. Take the unique destinations of the loaded parcels. Run Dijkstra from the hub and from every stop to get the shortest road distance between each pair.
4. Starting at the hub, repeatedly drive to the **closest unvisited stop**, then return to the hub. Join the Dijkstra paths to get turn-by-turn directions.
5. Convert the distance driven into arrival times (at 30 km/h) and check each parcel against its deadline.

**Assumptions.** There is one van, one trip and one hub. Roads are two-way. Weights are whole kilograms. The van travels at a constant speed.

## 3. Phase 2 — Package Prioritisation and Box Filling

### 3.1 Merge Sort

`merge_sort_parcels` splits the list in half, sorts each half recursively, and merges the two halves by comparing the key `(deadline, -density)`. Because the comparison uses `<=`, the left element wins a tie, which makes the sort stable.

- Recurrence: T(N) = 2T(N/2) + O(N), so **T(N) = O(N log N)**, with O(N) extra space.

Sorted sample parcels (van capacity 15 kg):

| Order | ID | Destination | Weight | Value | Deadline | Value/Weight |
|---|---|---|---|---|---|---|
| 1 | P06 | MG_Road(3) | 2 | 25 | 45 | 12.50 |
| 2 | P03 | Sector_14(1) | 3 | 35 | 45 | 11.67 |
| 3 | P04 | Golf_Course(4) | 5 | 50 | 60 | 10.00 |
| 4 | P02 | Sohna_Road(5) | 7 | 60 | 60 | 8.57 |
| 5 | P01 | Cyber_City(2) | 4 | 40 | 90 | 10.00 |
| 6 | P05 | Udyog_Vihar(6) | 6 | 45 | 120 | 7.50 |
| 7 | P07 | Golf_Course(4) | 8 | 55 | 150 | 6.88 |

P06 and P03 share deadline 45, so P06 comes first because of its higher density.

### 3.2 0/1 Knapsack (Dynamic Programming)

`dp[i][w]` is the best total value using only the first i parcels with w kg of space:

- dp[i][w] = dp[i−1][w] if weightᵢ > w
- dp[i][w] = max(dp[i−1][w], valueᵢ + dp[i−1][w − weightᵢ]) otherwise

The table is filled bottom-up. To recover the chosen parcels, the program walks back from dp[N][W]: if dp[i][w] ≠ dp[i−1][w], parcel i was taken.

- **Time O(N·W), space O(N·W).**

DP table for the sample (rows follow the sorted order, columns are capacity 0–15 kg):

```
Parcel |   0   1   2   3   4   5   6   7   8   9  10  11  12  13  14  15
None   |   0   0   0   0   0   0   0   0   0   0   0   0   0   0   0   0
P06    |   0   0  25  25  25  25  25  25  25  25  25  25  25  25  25  25
P03    |   0   0  25  35  35  60  60  60  60  60  60  60  60  60  60  60
P04    |   0   0  25  35  35  60  60  75  85  85 110 110 110 110 110 110
P02    |   0   0  25  35  35  60  60  75  85  85 110 110 120 120 135 145
P01    |   0   0  25  35  40  60  65  75  85 100 110 115 125 125 150 150
P05    |   0   0  25  35  40  60  65  75  85 100 110 115 125 125 150 150
P07    |   0   0  25  35  40  60  65  75  85 100 110 115 125 125 150 150
```

**Packing plan.** Load **P06, P03, P04 and P01**: 14 kg of the 15 kg capacity, total priority score **150**. P02, P05 and P07 wait for the next trip. P02 (value 60) is left out because P04 and P01 together give 90 for 9 kg, which beats P02's 60 for 7 kg in the space that remains.

Sorting does not change the knapsack's optimal value, since the DP considers every subset. What sorting gives is a packing list in delivery-priority order, and a predictable choice whenever two subsets tie on value.

## 4. Phase 3 — Route Maker and Graph Processing

### 4.1 Customer graph

![Graph output](screenshots/01_graph.png)

The sample network has 7 nodes and 10 roads across Gurugram.

### 4.2 Dijkstra's shortest paths from the hub

Dijkstra keeps a min-heap of (distance, node) pairs. It repeatedly removes the closest node it has not settled yet, and tries to shorten the distance to each neighbour through that node. A heap entry is skipped if a shorter distance to its node has already been found. A parent pointer is stored for every node so the actual path can be rebuilt. **Time O((V+E) log V), space O(V).**

| To | Distance (km) | Shortest path |
|---|---|---|
| Sector_14(1) | 4.0 | Hub → Sector_14 |
| Cyber_City(2) | 9.0 | Hub → Sector_14 → Cyber_City |
| MG_Road(3) | 6.5 | Hub → MG_Road |
| Golf_Course(4) | 10.5 | Hub → MG_Road → Golf_Course |
| Sohna_Road(5) | 8.0 | Hub → Sohna_Road |
| Udyog_Vihar(6) | 7.5 | Hub → Sector_14 → Udyog_Vihar |

Cyber_City shows why Dijkstra is needed: there is no direct road from the hub, and the shortest route (9.0 km through Sector_14) is not the one with the fewest roads.

### 4.3 Nearest-Neighbor TSP route

The loaded parcels need stops {1, 2, 3, 4}. The program runs Dijkstra from the hub and from each stop, which gives the road distance between every pair of stops. It then always drives to the closest stop not yet visited.

- **Stop order:** Hub → Sector_14 → Cyber_City → MG_Road → Golf_Course → Hub
- **Road route:** Hub → Sector_14 → Cyber_City → MG_Road → Golf_Course → MG_Road → Hub
- **Route length:** 4.0 + 5.0 + 2.5 + 4.0 + (4.0 + 6.5) = **26.0 km**

**Time O(K·(V+E) log V + K²)**, where K is the number of stops: K Dijkstra runs plus K greedy choices over at most K candidates.

**How good is the approximation?** `tools/nn_vs_optimal.py` tries every possible stop order (brute force) and compares the best one with the greedy route:

| Case | Nearest-neighbour | Optimal |
|---|---|---|
| Sample dataset | 26.0 km | 26.0 km |
| Unseen city2 dataset | 39.0 km | 39.0 km |
| 30 random graphs (≤ 7 stops) | on average 7.0% longer | worst case 20.6% longer; optimal in 7 of 30 |

### 4.4 Deadline check

Assuming the van averages 30 km/h:

| Parcel | Stop | Arrives (min) | Deadline (min) | Status |
|---|---|---|---|---|
| P06 | MG_Road | 23.0 | 45 | On time |
| P03 | Sector_14 | 8.0 | 45 | On time |
| P04 | Golf_Course | 31.0 | 60 | On time |
| P01 | Cyber_City | 18.0 | 90 | On time |

All 4 loaded parcels arrive on time.

![Phase 3 output](screenshots/03_dijkstra_tsp.png)

## 5. Phase 4 — Performance Testing and Optimisation

### 5.1 Correctness testing

`tests/test_planner.py` contains 13 unit tests. Each algorithm is checked against an independent method that is known to be correct:

| Algorithm | Checked against | Cases |
|---|---|---|
| Merge Sort | Python's built-in `sorted()` | 10 random lists of 200 parcels, an empty list, a single parcel, the sample order |
| 0/1 Knapsack | Brute force over every subset | 40 random cases with 0–10 parcels; the chosen weight never exceeds capacity; the 1-D version gives the same value; a case where no parcel fits |
| Dijkstra | Floyd–Warshall all-pairs | 5 random 30-node graphs from every source; the rebuilt path's length equals the reported distance; an unreachable node |
| NN-TSP | Validity checks | Starts and ends at the hub, visits every stop exactly once, uses only real roads, and its reported length equals the length recomputed with Dijkstra |
| CSV loader | Built-in dataset | `data/sample_*.csv` loads to exactly the built-in network and parcels |

All 13 tests pass:

![Tests](screenshots/06_tests.png)

The benchmark run also asserts on every dataset size that Merge Sort matches the built-in sort, that the 2-D and 1-D knapsacks agree, and that every tour visits every stop.

**Unseen dataset.** A second network (`data/city2_*`: 10 locations, 16 roads, 12 parcels, capacity 20 kg) runs without any code changes. It loads C08, C02, C11, C01 and C10 (20/20 kg, score 235). The route is Hub → Vasant_Kunj → Saket → Connaught → Hub, 39.0 km, and all 5 parcels arrive on time.

![Unseen dataset](screenshots/05_unseen_dataset.png)

### 5.2 Runtime results

The datasets are synthetic, generated from a fixed seed so the results can be reproduced. The graphs are connected, with E ≈ 3V. Each step was timed three times and the fastest run is reported. All times are in milliseconds.

| Dataset | N | W | V | K | Merge Sort | Knapsack 2-D | Knapsack 1-D | Dijkstra | NN-TSP | Total |
|---|---|---|---|---|---|---|---|---|---|---|
| Small | 50 | 100 | 25 | 12 | 0.603 | 1.701 | 0.748 | 0.063 | 0.858 | 3.226 |
| Medium | 250 | 300 | 75 | 53 | 4.276 | 26.370 | 12.044 | 0.199 | 11.685 | 42.530 |
| Large | 600 | 500 | 150 | 94 | 16.142 | 102.043 | 46.197 | 0.652 | 50.886 | 169.724 |
| X-Large | 1200 | 800 | 250 | 169 | 30.161 | 509.731 | 238.267 | 1.167 | 201.234 | 742.293 |

Total = Merge Sort + Knapsack 2-D + Dijkstra + NN-TSP. The 1-D knapsack is an alternative to the 2-D one, so it is not added to the total. Exact numbers change from run to run and machine to machine. The raw data is in `results/benchmark_results.csv`.

![Runtime chart](results/runtime_comparison.png)

### 5.3 Comparison of the major steps

- **The knapsack DP is the bottleneck.** N·W grows from 5,000 to 960,000 (192 times larger), and the time grows about 300 times. Up to the Large dataset the cost per table cell is steady at about 0.34 µs, which matches O(N·W). At X-Large it rises to about 0.53 µs because the 962,000-cell table no longer fits in the CPU cache.
- **Merge Sort grows as N log N predicts.** N log N grows 43.5 times from Small to X-Large, and the measured time grows about 50 times. Even at 1,200 parcels it takes about 30 ms.
- **A single Dijkstra run is the cheapest step**: about 1.2 ms on 250 nodes, because the graph is sparse and the heap keeps each step at O(log V).
- **NN-TSP is mostly repeated Dijkstra.** At X-Large it runs Dijkstra K = 169 times: 169 × 1.17 ms ≈ 197 ms, close to the measured 201 ms. The greedy selection itself, O(K²), costs very little in comparison.

### 5.4 Optimisations

**Implemented: space-optimised knapsack.** `knapsack_dp_optimized` keeps one row of length W+1 and updates it from high capacity to low, so each parcel is used at most once. For the X-Large case memory drops from 962,000 cells to 801. It also runs **2.1–2.3 times faster** because the smaller array stays in cache. The trade-off is that a single row cannot be traced back to find which parcels were chosen. The planner therefore uses the 2-D table when it needs the parcel list, and the 1-D version where only the value matters.

**Suggested future improvements:**

1. **Improve the route with 2-opt.** Repeatedly reversing any part of the route that makes it shorter typically removes most of the gap left by nearest-neighbour (7% on average here).
2. **Stop Dijkstra early.** Stop once every required stop has been settled, and build the stop-to-stop distance matrix once instead of on every call.
3. **Smaller knapsack tables.** Divide all weights and the capacity by their GCD, or use branch-and-bound or a value-based DP when W is large but N is small.
4. **Deadline-aware packing.** Today deadlines only set the sort order and are checked after routing. A next version could refuse to load any parcel the route cannot deliver on time.
5. **Several trips.** Run the planner again on the deferred parcels to plan the next trip, or split parcels across several vans.
6. **Faster implementation.** Vectorise the DP row update with NumPy or move hot loops into compiled code; the algorithms themselves would not change.

## 6. Phase 5 — Demonstration and Results

### 6.1 How to run

```
pip install -r requirements.txt
python mini_courier_planner.py
python mini_courier_planner.py --parcels data/city2_parcels.csv --roads data/city2_roads.csv --locations data/city2_locations.csv --capacity 20 --no-benchmark
python -m unittest discover -s tests -v
python tools/nn_vs_optimal.py
```

### 6.2 Output evidence

The complete output traces are saved in `results/sample_output.txt`, `results/city2_output.txt` and `results/test_output.txt`. The images in `screenshots/` are rendered from these traces.

![Phase 2 output](screenshots/02_sort_knapsack.png)

![Phase 4 output](screenshots/04_benchmarks.png)

### 6.3 Explanation of results

For the sample day, the planner loads 4 of the 7 parcels and reaches the highest possible priority score of 150 within 15 kg. It delivers them on a 26.0 km round trip, which brute force confirms is the shortest possible. Every parcel arrives at least 22 minutes before its deadline (P06: arrives at 23 min, deadline 45). Of the three deferred parcels, P05 and P07 have later deadlines and less value per kg. P02 has the same deadline as P04, but the 15 kg limit holds more value with P04 + P01 (90 for 9 kg) than with P02 (60 for 7 kg).

### 6.4 Complexity summary

| Step | Time | Space |
|---|---|---|
| Merge Sort | O(N log N) | O(N) |
| 0/1 Knapsack (2-D) | O(N·W) | O(N·W) |
| 0/1 Knapsack (1-D) | O(N·W) | O(W) |
| Dijkstra (binary heap) | O((V+E) log V) | O(V) |
| Nearest-Neighbor TSP | O(K·(V+E) log V + K²) | O(K·V) |
| Whole pipeline | O(N log N + N·W + K·(V+E) log V + K²) | O(N·W + K·V) |

### 6.5 Limitations

- The knapsack is pseudo-polynomial: it is fast only while W is moderate, and weights must be whole numbers.
- Nearest-neighbour gives no fixed guarantee on how close it is to the best route. Here it was within 21% of optimal in every tested case.
- The model has one van, one trip and a constant speed, and ignores traffic.

## 7. Conclusion

The Mini-Courier Planner combines sorting, dynamic programming, shortest paths and a greedy approximation into one working pipeline. Merge Sort and Dijkstra stay cheap as the input grows. The knapsack DP is the main cost, and keeping only one DP row cut its time roughly in half. The greedy route was optimal on both demo datasets and on average 7% from optimal on random graphs. Every algorithm was checked against an independent reference method on random inputs, and the program runs on an unseen dataset without code changes.

## Appendix — Project structure

```
DAA_Capstone/
├── mini_courier_planner.py     # all algorithms + demo + benchmarks
├── requirements.txt
├── README.md
├── REPORT.md / REPORT.docx     # this report
├── data/                       # sample and unseen CSV datasets
├── tests/test_planner.py       # 13 correctness tests
├── tools/                      # screenshot, diagram and NN-vs-optimal scripts
├── results/                    # output traces, benchmark CSV, runtime chart
├── screenshots/                # output evidence images
└── docs/design_flow.png        # Phase 1 design diagram
```
