
# router_cli.py - run show commands on the routers and save their configs
# Usage: python scripts/router_cli.py            (all routers)
#        python scripts/router_cli.py R1         (one router)

import sys

from netmiko import ConnectHandler

import settings
from gns3_api import get_nodes, get_project_id
from topology_data import ROUTERS

COMMANDS = [
    "show ip interface brief",
    "show ip ospf neighbor",
    "show ip route ospf"
]


def console_ports():
    return {
        n["name"]: n["console"]
        for n in get_nodes(get_project_id())
    }


# Connect to the router using Netmiko.
def connect(port):

    dev = ConnectHandler(
        device_type="cisco_ios_telnet",
        host=settings.GNS3_HOST,
        port=port,
        username="",
        password="",
        secret="",
        global_delay_factor=2,
        fast_cli=False,
        conn_timeout=30,
        read_timeout_override=60,
        global_cmd_verify=False
    )

    dev.enable()

    return dev


# Collect router information and configuration.
def collect(name, port):

    dev = connect(port)

    try:

        output = "".join(
            f"\n=== {c} ===\n"
            f"{dev.send_command(c, read_timeout=30)}\n"
            for c in COMMANDS
        )

        config = dev.send_command(
            "show running-config",
            read_timeout=60
        )

    finally:

        dev.disconnect()

    (settings.RESULTS / f"{name}_show.txt").write_text(
        output
    )

    (settings.CONFIGS / f"{name}_running.cfg").write_text(
        config + "\n"
    )

    print(f"\n######## {name} ########{output}")


# Main program.
if __name__ == "__main__":

    wanted = sys.argv[1:] or list(ROUTERS)

    ports = console_ports()

    for name in wanted:

        if name not in ports:

            print(f"{name}: not found in the GNS3 project")
            continue

        try:

            collect(name, ports[name])

        except Exception as e:

            print(f"{name}: failed - {e}")
