# gns3_api.py - read the live GNS3 project through the REST API (GNS3 2.2)
import requests

import settings

BASE = f"http://{settings.GNS3_HOST}:{settings.GNS3_PORT}/v2"


def _auth():
    return (settings.GNS3_USER, settings.GNS3_PASSWORD) if settings.GNS3_USER else None


def _other_port_hint():
    """If our port is wrong, see whether GNS3 answers on a common one."""
    for port in (3080, 3073, 3000):
        if port == settings.GNS3_PORT:
            continue
        try:
            r = requests.get(f"http://{settings.GNS3_HOST}:{port}/v2/version", timeout=2)
        except requests.RequestException:
            continue
        if r.status_code in (200, 401):
            return f"\nGNS3 DOES answer on port {port}. Set \"gns3_port\": {port} in local_settings.json."
    return "\nNo GNS3 answered on ports 3080, 3073 or 3000. Is GNS3 open? Check Edit > Preferences > Server."


def _get(path):
    try:
        r = requests.get(BASE + path, auth=_auth(), timeout=10)
    except requests.RequestException as e:
        raise SystemExit(f"Cannot reach GNS3 at {BASE}{_other_port_hint()}\n({type(e).__name__})")
    if r.status_code == 401:
        if settings.GNS3_USER:
            why = "The username or password is wrong."
        else:
            why = "GNS3 needs a login but none was found."
        raise SystemExit(f"GNS3 rejected the login (port {settings.GNS3_PORT}). {why}\n"
                         "Run: python scripts/gns3_check.py   for a step-by-step diagnosis.")
    r.raise_for_status()
    return r.json()


def get_project_id():
    projects = _get("/projects")
    wanted = settings.PROJECT_NAME.strip().lower()
    for p in projects:
        if p["name"] == settings.PROJECT_NAME or p["name"].strip().lower() == wanted:
            if p["status"] != "opened":
                raise SystemExit(f"Project '{p['name']}' found but not open. Open it in GNS3.")
            return p["project_id"]
    names = ", ".join(f"'{p['name']}'" for p in projects) or "none"
    raise SystemExit(f"Project '{settings.PROJECT_NAME}' not found. Available: {names}")


def get_nodes(pid):
    return _get(f"/projects/{pid}/nodes")


def get_links(pid):
    return _get(f"/projects/{pid}/links")


if __name__ == "__main__":
    pid = get_project_id()
    nodes = get_nodes(pid)
    names = {n["node_id"]: n["name"] for n in nodes}
    print("Project ID:", pid)

    print("\nNODES")
    for n in nodes:
        print(f'{n["name"]:10} {n["node_type"]:16} {n["status"]:8} console={n.get("console")}')

    print("\nLINKS")
    for link in get_links(pid):
        ends = [f'{names[e["node_id"]]} ({e["adapter_number"]}/{e["port_number"]})'
                for e in link["nodes"]]
        state = "  [SUSPENDED]" if link.get("suspend") else ""
        print("  <->  ".join(ends) + state)
