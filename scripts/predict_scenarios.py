# predict_scenarios.py - twin predictions for baseline and failure scenarios
import csv

from settings import RESULTS
from twin_model import build_twin, predict_path

SCENARIOS = [  # (name, failed_links, failed_nodes)
    ("Baseline", [], []),
    ("S1: link R1-R2 down", [("R1", "R2")], []),
    ("S2: router R2 down", [], ["R2"]),
    ("S3: router R3 down", [], ["R3"]),
]
PAIRS = [("PC1", "PC3"), ("PC4", "PC2")]

G = build_twin()
rows = []
for name, links, nodes in SCENARIOS:
    for src, dst in PAIRS:
        res = predict_path(G, src, dst, links, nodes)
        if res is None:
            rows.append([name, f"{src}->{dst}", "UNREACHABLE", "-", "-", "-"])
        else:
            path, _, metric = res
            rows.append([name, f"{src}->{dst}", "REACHABLE",
                         " -> ".join(path), metric, len(path) + 1])

with open(RESULTS / "predictions.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["scenario", "pair", "predicted_reachability", "predicted_router_path",
                "predicted_ospf_metric", "predicted_trace_hops"])
    w.writerows(rows)

for row in rows:
    print(" | ".join(str(x) for x in row))
