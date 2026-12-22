# gen_configs.py - generate reference router configs from topology_data.py
from ipaddress import ip_network

from settings import CONFIGS
from topology_data import OSPF, ROUTERS


def build_config(name, router):
    lines = [f"hostname {name}", "!"]
    for port, i in router["interfaces"].items():
        lines += [f"interface FastEthernet{port[1:]}",
                  f" ip address {i['ip']} {i['mask']}",
                  " no shutdown", "!"]
    lines += [f"router ospf {OSPF['process_id']}",
              f" router-id {router['router_id']}"]
    lines += [f" passive-interface FastEthernet{p[1:]}" for p in router["passive"]]
    for i in router["interfaces"].values():
        net = ip_network(f"{i['ip']}/{i['prefix']}", strict=False)
        lines.append(f" network {net.network_address} {net.hostmask} area {OSPF['area']}")
    lines += ["!", "end"]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    for name, router in ROUTERS.items():
        path = CONFIGS / f"{name}.cfg"
        path.write_text(build_config(name, router))
        print("Wrote", path)
