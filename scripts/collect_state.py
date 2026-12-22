
# collect_state.py
# Automatically collect router information
# without overwriting previous results.

import argparse
from pathlib import Path
from datetime import datetime

import gns3_api
from router_cli import connect


# Cisco commands to collect network information.
COMMANDS = [
    "show ip interface brief",
    "show ip ospf neighbor",
    "show ip route ospf",
    "show ip ospf interface",
    "show ip route"
]


def collect_state(label="baseline", folder=None):

    # Get the current GNS3 project and devices.
    pid = gns3_api.get_project_id()
    nodes = gns3_api.get_nodes(pid)

    # Create a separate results folder.
    if folder is None:

        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        folder = (
            Path(__file__).resolve().parent.parent
            / "results"
            / "automation"
            / f"{label}_{timestamp}"
        )

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)

    summary = []
    print(f"\nCollecting network state: {label}")

    # Collect information from each router.
    for name in ("R1", "R2", "R3"):

        node = next(
            (n for n in nodes if n["name"] == name),
            None
        )

        filename = folder / f"{name}_state.txt"

        if node is None:
            message = f"{name}: NOT FOUND"
            print(message)
            summary.append(message)
            continue

        status = node["status"]

        print(f"\n{name}: {status}")

        # Do not connect to a stopped router.
        if status != "started":

            message = (
                f"{name}: {status.upper()} - "
                "CLI collection skipped."
            )

            filename.write_text(
                message + "\n",
                encoding="utf-8"
            )

            summary.append(message)
            print(message)
            continue

        dev = None

        output = [
            f"Router: {name}",
            f"Scenario: {label}",
            f"Status: {status}",
            f"Collection started: "
            f"{datetime.now().isoformat()}",
            ""
        ]

        errors = []

        try:

            dev = connect(node["console"])

            for command in COMMANDS:

                print(f"  Running: {command}")

                output.append(
                    f"\n=== {command} ===\n"
                )

                try:
                    result = dev.send_command(
                        command,
                        read_timeout=30
                    )

                    output.append(result)

                except Exception as error:

                    errors.append(command)

                    output.append(
                        f"ERROR: {error}"
                    )

        except Exception as error:

            errors.append("Connection")
            output.append(f"ERROR: {error}")

        finally:

            if dev is not None:
                dev.disconnect()

        output.append(
            f"\nCollection finished: "
            f"{datetime.now().isoformat()}"
        )

        filename.write_text(
            "\n".join(output),
            encoding="utf-8"
        )

        if errors:
            message = f"{name}: INCOMPLETE"
        else:
            message = f"{name}: COLLECTED"

        summary.append(message)
        print(message)

    # Save the collection summary.
    summary_file = folder / "summary.txt"

    summary_file.write_text(
        "\n".join(summary) + "\n",
        encoding="utf-8"
    )

    print("\n--- COLLECTION SUMMARY ---")

    for message in summary:
        print(message)

    print(f"\nResults saved to: {folder}")

    return folder


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Collect GNS3 router state"
    )

    parser.add_argument(
        "label",
        nargs="?",
        default="baseline",
        choices=[
            "baseline",
            "link_failure",
            "router_failure",
            "restored"
        ]
    )

    args = parser.parse_args()

    collect_state(args.label)
