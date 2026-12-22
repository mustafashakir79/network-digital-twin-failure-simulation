# make_mapping.py - mapping table: reference <-> GNS3 <-> NetworkX
import csv

from settings import RESULTS
from topology_data import gns3_name
from twin_model import build_twin

DEVICE_TYPE = {"router": "Cisco c7200 (Dynamips)",
               "switch": "GNS3 Ethernet switch",
               "host": "VPCS"}

G = build_twin()

with open(RESULTS / "mapping_devices.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["reference_name", "gns3_node", "networkx_node",
                "role", "emulated_as", "router_id_or_ip"])
    for n, d in G.nodes(data=True):
        ident = d.get("router_id") or d.get("ip") or "-"
        w.writerow([n, gns3_name(n), n, d["type"], DEVICE_TYPE[d["type"]], ident])

with open(RESULTS / "mapping_links.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["link", "subnet", "ospf_cost", "port_a", "port_b"])
    for a, b, d in G.edges(data=True):
        ports = d["ports"]
        w.writerow([f"{a}-{b}", d.get("subnet", "L2 only"), d["cost"],
                    f"{a}:{ports.get(a, '-')}", f"{b}:{ports.get(b, '-')}"])

print("Wrote mapping_devices.csv and mapping_links.csv in", RESULTS)
