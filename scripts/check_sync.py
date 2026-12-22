# check_sync.py - do the GNS3 nodes, links and ports match the twin?
from gns3_api import get_links, get_nodes, get_project_id
from topology_data import gns3_name
from twin_model import build_twin


def twin_links(G):
    links = set()
    for a, b, d in G.edges(data=True):
        links.add(frozenset((gns3_name(n), d["ports"].get(n, "")) for n in (a, b)))
    return links


def live_links(nodes, links):
    info = {n["node_id"]: n for n in nodes}
    result = set()
    for link in links:
        if link.get("suspend") or len(link["nodes"]) != 2:
            continue  # a suspended link counts as down
        ends = []
        for e in link["nodes"]:
            node = info[e["node_id"]]
            is_router = node["node_type"] == "dynamips"
            port = f'f{e["adapter_number"]}/{e["port_number"]}' if is_router else ""
            ends.append((node["name"], port))
        result.add(frozenset(ends))
    return result


def show(link):
    return " <-> ".join(sorted(f"{n} {p}".strip() for n, p in link))


if __name__ == "__main__":
    pid = get_project_id()
    nodes = get_nodes(pid)
    G = build_twin()
    twin, live = twin_links(G), live_links(nodes, get_links(pid))
    status = {n["name"]: n["status"] for n in nodes}

    problems = []
    for n in G.nodes:
        name = gns3_name(n)
        if name not in status:
            problems.append(f"Node missing in GNS3: {name}")
        elif status[name] != "started":
            problems.append(f"Node not running: {name}")
    problems += [f"In twin but not in GNS3: {show(x)}" for x in twin - live]
    problems += [f"In GNS3 but not in twin: {show(x)}" for x in live - twin]

    print("\n".join(problems))
    print("OUT OF SYNC" if problems else "IN SYNC")
