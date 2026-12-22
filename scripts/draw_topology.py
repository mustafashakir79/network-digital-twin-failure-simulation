# draw_topology.py - draws the twin, normal state and link-failure state
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx

from settings import SCREENSHOTS
from twin_model import build_twin

G = build_twin()
pos = {"R1": (0, 0), "R2": (4, 0), "R3": (2, -2),
       "SW1": (-1.5, 0), "SW2": (5.5, 0),
       "PC1": (-3, 1), "PC2": (-3, -1), "PC3": (7, 1), "PC4": (7, -1)}
colors = {"router": "#4C8BF5", "switch": "#9AA0A6", "host": "#34A853"}


def draw(ax, graph, title):
    nx.draw_networkx_nodes(graph, pos, ax=ax, node_size=900,
                           node_color=[colors[G.nodes[n]["type"]] for n in graph.nodes])
    nx.draw_networkx_labels(graph, pos, ax=ax, font_size=8)
    nx.draw_networkx_edges(graph, pos, ax=ax)
    labels = {(a, b): d["cost"] for a, b, d in graph.edges(data=True) if d["cost"] > 0}
    nx.draw_networkx_edge_labels(graph, pos, edge_labels=labels, ax=ax, font_size=8)
    ax.set_title(title)
    ax.axis("off")


failed = G.copy()
failed.remove_edge("R1", "R2")
fig, axes = plt.subplots(1, 2, figsize=(14, 5))
draw(axes[0], G, "Normal state")
draw(axes[1], failed, "Failure: R1-R2 link down")
plt.tight_layout()
plt.savefig(SCREENSHOTS / "twin_topology.png", dpi=150)
print("Saved", SCREENSHOTS / "twin_topology.png")
