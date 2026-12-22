# settings.py - paths and GNS3 connection settings
# Priority: environment variable > local_settings.json > GNS3's own config > default.
# An empty value in local_settings.json counts as "not set".
import configparser
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIGS = ROOT / "configs"
RESULTS = ROOT / "results"
SCREENSHOTS = ROOT / "screenshots"
for folder in (CONFIGS, RESULTS, SCREENSHOTS):
    folder.mkdir(exist_ok=True)

_file = ROOT / "local_settings.json"
try:
    _local = json.loads(_file.read_text(encoding="utf-8-sig")) if _file.exists() else {}
except ValueError as e:
    raise SystemExit(f"local_settings.json is not valid JSON (missing comma or quote?): {e}")


def _find(obj, key):
    """Return the first dict stored under `key` anywhere in nested JSON."""
    if isinstance(obj, dict):
        if isinstance(obj.get(key), dict):
            return obj[key]
        for v in obj.values():
            hit = _find(v, key)
            if hit:
                return hit
    elif isinstance(obj, list):
        for v in obj:
            hit = _find(v, key)
            if hit:
                return hit
    return None


def _read_gns3_config():
    """Look for the local server port and login that GNS3 stored (Windows)."""
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return {}, "none"
    folder = Path(appdata) / "GNS3" / "2.2"
    found, source = {}, "none"

    try:  # GUI config (JSON)
        data = json.loads((folder / "gns3_gui.conf").read_text(encoding="utf-8-sig"))
        server = _find(data, "local_server") or {}
        if server.get("port"):
            found["gns3_port"] = server["port"]
        if server.get("auth") and server.get("user") and server.get("password"):
            found["gns3_user"], found["gns3_password"] = server["user"], server["password"]
        if found:
            source = "gns3_gui.conf"
    except (OSError, ValueError):
        pass

    if "gns3_user" not in found:  # server config (ini), second chance
        try:
            ini = configparser.ConfigParser()
            ini.read(folder / "gns3_server.ini", encoding="utf-8-sig")
            s = ini["Server"] if ini.has_section("Server") else {}
            if s.get("auth", "false").lower() == "true" and s.get("user") and s.get("password"):
                found["gns3_user"], found["gns3_password"] = s["user"], s["password"]
                if s.get("port") and "gns3_port" not in found:
                    found["gns3_port"] = s["port"]
                source = "gns3_server.ini"
        except (configparser.Error, OSError, KeyError):
            pass
    return found, source


_gui, GNS3_CONFIG_SOURCE = _read_gns3_config()


def _get(key, default):
    if os.environ.get(key.upper()):
        return os.environ[key.upper()]
    if _local.get(key) not in (None, ""):
        return _local[key]
    return _gui.get(key, default)


GNS3_HOST = _get("gns3_host", "127.0.0.1")
GNS3_PORT = int(_get("gns3_port", 3080))
GNS3_USER = _get("gns3_user", "")
GNS3_PASSWORD = _get("gns3_password", "")
PROJECT_NAME = _get("project_name", "digital_twin_triangle")

if __name__ == "__main__":  # python scripts/settings.py -> what will be used
    print("Host    :", GNS3_HOST)
    print("Port    :", GNS3_PORT)
    print("User    :", GNS3_USER or "(none)")
    print("Password:", "set" if GNS3_PASSWORD else "(none)")
    print("Project :", PROJECT_NAME)
    print("Taken from GNS3 config file:", GNS3_CONFIG_SOURCE, sorted(_gui))
