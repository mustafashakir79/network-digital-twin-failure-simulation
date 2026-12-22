# twin_model.py - NetworkX digital twin of the reference network
import networkx as nx

from topology_data import HOSTS, LINKS, OSPF, ROUTERS, SWITCHES

LAN_COST = OSPF["lan_cost"]


def build_twin():
    G = nx.Graph()
    for name, r in ROUTERS.items():
        G.add_node(name, type="router", router_id=r["router_id"])
    for name in SWITCHES:
        G.add_node(name, type="switch")
    for name, h in HOSTS.items():
        G.add_node(name, type="host", ip=h["ip"], gateway=h["gateway"])

    for link in LINKS:
        (a, port_a), (b, port_b) = link["a"], link["b"]
        G.add_edge(a, b, cost=link["ospf_cost"], subnet=link["subnet"],
                   ports={a: port_a, b: port_b})

    # Layer 2 edges (no OSPF cost)
    for name, h in HOSTS.items():
        G.add_edge(name, h["switch"], cost=0, ports={})
    for sw in SWITCHES:
        router = next(h["router"] for h in HOSTS.values() if h["switch"] == sw)
        G.add_edge(sw, router, cost=0, ports={router: "f0/0"})
    return G


def router_graph(G):
    return G.subgraph([n for n, d in G.nodes(data=True) if d["type"] == "router"]).copy()


def predict_path(G, src, dst, failed_links=(), failed_nodes=()):
    """Return (router_path, link_cost, ospf_metric), or None if unreachable."""
    F = G.copy()
    F.remove_edges_from(failed_links)
    F.remove_nodes_from(failed_nodes)
    if src not in F or dst not in F:
        return None

    # Same LAN: traffic stays on the switch
    if HOSTS[src]["switch"] == HOSTS[dst]["switch"]:
        return ([], 0, 0) if nx.has_path(F, src, dst) else None

    try:
        path = nx.shortest_path(F, src, dst, weight="cost")
    except nx.NetworkXNoPath:
        return None
    routers = [n for n in path if F.nodes[n]["type"] == "router"]
    cost = sum(F[a][b]["cost"] for a, b in zip(routers, routers[1:]))
    return routers, cost, cost + LAN_COST


if __name__ == "__main__":
    path, cost, metric = predict_path(build_twin(), "PC1", "PC3")
    print("Baseline PC1 -> PC3:", " -> ".join(path), f"| cost {cost} | OSPF metric {metric}")
