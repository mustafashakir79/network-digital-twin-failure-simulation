# topology_data.py - single source of truth for the reference network


def _if(ip, prefix, role):
    mask = "255.255.255.0" if prefix == 24 else "255.255.255.252"
    return {"ip": ip, "mask": mask, "prefix": prefix, "role": role}


ROUTERS = {
    "R1": {"router_id": "1.1.1.1", "passive": ["f0/0"], "interfaces": {
        "f0/0": _if("192.168.10.1", 24, "lan"),
        "f1/0": _if("10.0.12.1", 30, "link"),
        "f1/1": _if("10.0.13.1", 30, "link")}},
    "R2": {"router_id": "2.2.2.2", "passive": ["f0/0"], "interfaces": {
        "f0/0": _if("192.168.20.1", 24, "lan"),
        "f1/0": _if("10.0.12.2", 30, "link"),
        "f1/1": _if("10.0.23.1", 30, "link")}},
    "R3": {"router_id": "3.3.3.3", "passive": [], "interfaces": {
        "f0/0": _if("10.0.13.2", 30, "link"),
        "f0/1": _if("10.0.23.2", 30, "link")}},
}

SWITCHES = {"SW1": {"name_in_gns3": "Switch1"},
            "SW2": {"name_in_gns3": "Switch2"}}

HOSTS = {
    name: {"ip": ip, "mask": "255.255.255.0", "gateway": gw, "router": r, "switch": sw}
    for name, ip, gw, r, sw in [
        ("PC1", "192.168.10.10", "192.168.10.1", "R1", "SW1"),
        ("PC2", "192.168.10.11", "192.168.10.1", "R1", "SW1"),
        ("PC3", "192.168.20.10", "192.168.20.1", "R2", "SW2"),
        ("PC4", "192.168.20.11", "192.168.20.1", "R2", "SW2"),
    ]
}

# Router-to-router links (these run OSPF)
LINKS = [
    {"id": "R1-R2", "a": ("R1", "f1/0"), "b": ("R2", "f1/0"), "subnet": "10.0.12.0/30", "ospf_cost": 1},
    {"id": "R1-R3", "a": ("R1", "f1/1"), "b": ("R3", "f0/0"), "subnet": "10.0.13.0/30", "ospf_cost": 1},
    {"id": "R2-R3", "a": ("R2", "f1/1"), "b": ("R3", "f0/1"), "subnet": "10.0.23.0/30", "ospf_cost": 1},
]

# LAN subnets, each owned by one router
LANS = {
    "LAN1": {"subnet": "192.168.10.0/24", "router": "R1", "switch": "SW1"},
    "LAN2": {"subnet": "192.168.20.0/24", "router": "R2", "switch": "SW2"},
}

OSPF = {"process_id": 1, "area": 0, "lan_cost": 1}


def gns3_name(node):
    """Name of a twin node on the GNS3 canvas."""
    return SWITCHES.get(node, {}).get("name_in_gns3", node)
