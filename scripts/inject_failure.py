# inject_failure.py
# Automatically inject and restore network failures in GNS3.

import argparse
import requests
import gns3_api


# Send a control request to GNS3.
def send_request(method, path, data=None):
    response = requests.request(
        method,
        gns3_api.BASE + path,
        auth=gns3_api._auth(),
        json=data,
        timeout=60
    )

    response.raise_for_status()
    return response


# Find a router using its name.
def find_node(pid, name):
    for node in gns3_api.get_nodes(pid):
        if node["name"] == name:
            return node

    raise ValueError(f"Node {name} not found.")


# Find the cable connecting two routers.
def find_link(pid, router1, router2):
    node1 = find_node(pid, router1)
    node2 = find_node(pid, router2)

    wanted = {node1["node_id"], node2["node_id"]}

    matches = []

    for link in gns3_api.get_links(pid):
        endpoints = {
            end["node_id"] for end in link["nodes"]
        }

        if endpoints == wanted:
            matches.append(link)

    if len(matches) != 1:
        raise ValueError(
            f"Expected one link between {router1} "
            f"and {router2}, found {len(matches)}."
        )

    return matches[0]


# Suspend or resume a cable.
def set_link(pid, router1, router2, suspend):
    link = find_link(pid, router1, router2)
    link_id = link["link_id"]

    send_request(
        "PUT",
        f"/projects/{pid}/links/{link_id}",
        {"suspend": suspend}
    )

    # Verify the new state.
    updated = find_link(pid, router1, router2)

    if updated.get("suspend") != suspend:
        raise RuntimeError("Link state not verified.")

    state = "SUSPENDED" if suspend else "RESUMED"

    print(f"SUCCESS: {router1}-{router2} link {state}")


# Stop or start a specific router.
def set_router(pid, router, action):
    if action not in ("stop", "start"):
        raise ValueError("Invalid router action.")

    node = find_node(pid, router)
    node_id = node["node_id"]

    send_request(
        "POST",
        f"/projects/{pid}/nodes/{node_id}/{action}",
        {}
    )

    # Verify the new state.
    updated = find_node(pid, router)
    expected = "stopped" if action == "stop" else "started"

    if updated["status"] != expected:
        raise RuntimeError("Router state not verified.")

    print(f"SUCCESS: {router} {expected.upper()}")


# Display current router and link states.
def show_status(pid):
    nodes = gns3_api.get_nodes(pid)

    print("\nROUTER STATUS")

    for node in nodes:
        if node["name"] in ("R1", "R2", "R3"):
            print(f'{node["name"]}: {node["status"]}')

    print("\nLINK STATUS")

    names = {
        node["node_id"]: node["name"]
        for node in nodes
    }

    for link in gns3_api.get_links(pid):
        ends = [
            names[end["node_id"]]
            for end in link["nodes"]
        ]

        state = (
            "SUSPENDED"
            if link.get("suspend")
            else "ACTIVE"
        )

        print(f'{" - ".join(ends)}: {state}')


# Main program.
def main():
    parser = argparse.ArgumentParser(
        description="GNS3 automatic failure injection"
    )

    parser.add_argument(
        "action",
        choices=[
            "status",
            "link-down",
            "link-up",
            "router-down",
            "router-up"
        ]
    )

    args = parser.parse_args()

    pid = gns3_api.get_project_id()

    try:
        if args.action == "status":
            show_status(pid)

        elif args.action == "link-down":
            set_link(pid, "R1", "R2", True)

        elif args.action == "link-up":
            set_link(pid, "R1", "R2", False)

        elif args.action == "router-down":
            set_router(pid, "R2", "stop")

        elif args.action == "router-up":
            set_router(pid, "R2", "start")

    except (requests.RequestException,
            ValueError, RuntimeError) as error:

        print(f"ERROR: {error}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()