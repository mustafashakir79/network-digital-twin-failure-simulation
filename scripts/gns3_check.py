# gns3_check.py - diagnose the GNS3 connection step by step
import requests

import settings

HOST = settings.GNS3_HOST
print(f"Settings: host={HOST} port={settings.GNS3_PORT} user={settings.GNS3_USER or '(none)'} "
      f"password={'set' if settings.GNS3_PASSWORD else '(none)'} project='{settings.PROJECT_NAME}'")
print(f"Login/port source: local_settings.json first, then GNS3 config ({settings.GNS3_CONFIG_SOURCE})\n")


def probe(port, auth=None):
    try:
        r = requests.get(f"http://{HOST}:{port}/v2/version", auth=auth, timeout=3)
        return r.status_code
    except requests.RequestException:
        return None


print("STEP 1: which port does GNS3 listen on?")
answering = []
for port in sorted({settings.GNS3_PORT, 3080, 3073, 3000}):
    code = probe(port)
    label = {200: "answers, no login needed", 401: "answers, LOGIN REQUIRED"}.get(code, "nothing there")
    print(f"  port {port}: {label}")
    if code in (200, 401):
        answering.append((port, code))
if not answering:
    raise SystemExit("\nGNS3 is not reachable. Open GNS3 first, then run this again.")

answering_ports = [p for p, _ in answering]
if settings.GNS3_PORT not in answering_ports:
    raise SystemExit(f"\nFIX: your gns3_port ({settings.GNS3_PORT}) is wrong. "
                     f"Set \"gns3_port\": {answering_ports[0]} in local_settings.json.")

print("\nSTEP 2: does the login work?")
auth = (settings.GNS3_USER, settings.GNS3_PASSWORD) if settings.GNS3_USER else None
code = probe(settings.GNS3_PORT, auth)
if code == 200:
    print("  OK, GNS3 accepts these settings.")
elif code == 401:
    raise SystemExit("  REJECTED. Fix: put the GNS3 user and password in local_settings.json, "
                     "or untick 'Protect server with password' (needs the project closed).")
else:
    raise SystemExit(f"  Unexpected answer: {code}")

print("\nSTEP 3: projects")
base = f"http://{HOST}:{settings.GNS3_PORT}/v2"
projects = requests.get(base + "/projects", auth=auth, timeout=10).json()
for p in projects:
    mark = "  <-- your project" if p["name"].strip().lower() == settings.PROJECT_NAME.strip().lower() else ""
    print(f"  '{p['name']}' ({p['status']}){mark}")
mine = [p for p in projects if p["name"].strip().lower() == settings.PROJECT_NAME.strip().lower()]
if not mine:
    raise SystemExit(f"\nFIX: project_name '{settings.PROJECT_NAME}' not in the list. Copy a name from above.")
if mine[0]["status"] != "opened":
    raise SystemExit("\nFIX: open the project in GNS3.")

print("\nSTEP 4: nodes")
nodes = requests.get(f"{base}/projects/{mine[0]['project_id']}/nodes", auth=auth, timeout=10).json()
for n in nodes:
    print(f"  {n['name']:10} {n['status']}")
print("\nALL GOOD. Now run: python scripts/check_sync.py")
