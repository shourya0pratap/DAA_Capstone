# Mini-Courier Planner

Capstone project for **Design & Analysis of Algorithms (ETCCDA302)**.

Given a list of parcels and a road network, the planner:

1. **Sorts** parcels by deadline, then by value per kg, using Merge Sort.
2. **Packs** the van with the most valuable set of parcels that fits, using 0/1 Knapsack DP.
3. **Finds shortest road paths** with Dijkstra's algorithm.
4. **Plans the delivery route** with the Nearest-Neighbor TSP approximation, then checks each parcel's deadline.
5. **Benchmarks** every step on small to extra-large datasets and saves a runtime chart.

The full write-up is in **[REPORT.md](REPORT.md)**, also available as `REPORT.docx`.

## Requirements

- Python 3.9 or newer
- matplotlib

```
pip install -r requirements.txt
```

## How to run

Built-in Gurugram demo, followed by the benchmarks:

```
python mini_courier_planner.py
```

Demo only, without benchmarks:

```
python mini_courier_planner.py --no-benchmark
```

Any other dataset, given as CSV files:

```
python mini_courier_planner.py --parcels data/city2_parcels.csv --roads data/city2_roads.csv --locations data/city2_locations.csv --capacity 20 --no-benchmark
```

| Option | Meaning |
|---|---|
| `--parcels` | CSV with columns `parcel_id,destination,weight,value,deadline` |
| `--roads` | CSV with columns `u,v,distance` (two-way roads, in km) |
| `--locations` | Optional CSV with columns `node_id,name`. Node 0 is the hub |
| `--capacity` | Van capacity in kg (default 15) |
| `--no-benchmark` | Skip the Phase 4 benchmarks |
| `--output-dir` | Folder for the chart and benchmark CSV (default `results`) |

## Tests

```
python -m unittest discover -s tests -v
```

The 13 tests compare each algorithm against an independent reference: the built-in sort, a brute-force knapsack, Floyd–Warshall, and tour-validity checks.

## Regenerating the evidence

```
python mini_courier_planner.py > results/sample_output.txt
python mini_courier_planner.py --parcels data/city2_parcels.csv --roads data/city2_roads.csv --locations data/city2_locations.csv --capacity 20 --no-benchmark > results/city2_output.txt
python -m unittest discover -s tests -v 2> results/test_output.txt
python tools/render_screenshots.py
python tools/draw_design.py
python tools/nn_vs_optimal.py
```

On Windows, set `PYTHONUTF8=1` before redirecting output to a file.

## Project structure

| Path | Contents |
|---|---|
| `mini_courier_planner.py` | All algorithms, the demonstration and the benchmarks |
| `data/` | `sample_*` (the built-in demo as CSV) and `city2_*` (an unseen dataset) |
| `tests/test_planner.py` | Correctness tests |
| `results/` | Output traces, `benchmark_results.csv`, `runtime_comparison.png` |
| `screenshots/` | Output evidence images |
| `docs/design_flow.png` | Phase 1 design diagram |
| `tools/` | Scripts that draw the diagram and screenshots, and compare NN-TSP with the optimal route |
| `REPORT.md`, `REPORT.docx` | Final report |

## Sample result

Van capacity 15 kg, 7 parcels:

- Loaded: P06, P03, P04, P01 (14 kg, score 150)
- Route: Hub → Sector_14 → Cyber_City → MG_Road → Golf_Course → Hub, **26.0 km**, the shortest possible route
- All 4 parcels arrive before their deadlines
