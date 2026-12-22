
# run_scenario.py
# Perform a complete automated network failure experiment.

import argparse
import csv
import json
import time

from pathlib import Path
from datetime import datetime

import gns3_api

from inject_failure import (
    set_link,
    set_router,
    find_link
)

from measure_ping import measure_ping
from collect_state import collect_state


def run_scenario(scenario):

    pid = gns3_api.get_project_id()

    # Check that all routers are running.
    nodes = gns3_api.get_nodes(pid)

    statuses = {
        node["name"]: node["status"]
        for node in nodes
    }

    for name in ("R1", "R2", "R3", "PC1", "PC3"):

        if statuses.get(name) != "started":
            raise RuntimeError(
                f"{name} is not running."
            )

    # Check that the primary link is active.
    if find_link(pid, "R1", "R2").get("suspend"):
        raise RuntimeError(
            "Restore the R1-R2 link first."
        )

    # Create a unique experiment folder.
    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    folder = (
        Path(__file__).resolve().parent.parent
        / "results"
        / "automation"
        / f"{scenario}_{timestamp}"
    )

    folder.mkdir(parents=True, exist_ok=True)

    print(f"\nSCENARIO: {scenario}")

    # Verify normal connectivity before testing.
    print("\n--- BASELINE CONNECTIVITY ---")

    baseline = measure_ping(
        "PC1", "192.168.20.10", 5
    )

    if (
        len(baseline) != 5
        or any(
            r["status"] != "SUCCESS"
            or str(r["ttl"]) != "62"
            for r in baseline
        )
    ):
        raise RuntimeError(
            "Baseline not ready. Wait for OSPF "
            "and try again."
        )

    # Collect normal router state.
    collect_state(
        "baseline",
        folder / "before_failure"
    )

    failure_time = None
    failure_attempted = False
    failure_confirmed = False
    normal_replies = 0

    # This function runs after each ping result.
    def inject_after_ping(result, start_time):

        nonlocal failure_time
        nonlocal failure_attempted
        nonlocal failure_confirmed
        nonlocal normal_replies

        if failure_attempted:
            return

        if (
            result["status"] == "SUCCESS"
            and str(result["ttl"]) == "62"
        ):
            normal_replies += 1

        # Inject failure after 10 normal replies.
        if normal_replies == 10:

            print("\n--- INJECTING FAILURE ---")

            failure_attempted = True

            failure_time = (
                time.monotonic() - start_time
            )

            if scenario == "link_failure":
                set_link(pid, "R1", "R2", True)

            elif scenario == "router_failure":
                set_router(pid, "R2", "stop")

            failure_confirmed = True

            print(
                f"Failure requested at "
                f"{failure_time:.3f} seconds\n"
            )

    try:

        # Run ping and automatically inject failure.
        results = measure_ping(
            "PC1",
            "192.168.20.10",
            100,
            on_result=inject_after_ping
        )

        # Save every recorded ping result.
        csv_file = folder / "ping_results.csv"

        with open(
            csv_file,
            "w",
            newline="",
            encoding="utf-8"
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=[
                    "sequence",
                    "elapsed_seconds",
                    "status",
                    "ttl",
                    "latency_ms"
                ]
            )

            writer.writeheader()
            writer.writerows(results)

        successful = sum(
            r["status"] == "SUCCESS"
            for r in results
        )

        timeouts = sum(
            r["status"] == "TIMEOUT"
            for r in results
        )

        unreachable = sum(
            r["status"] == "UNREACHABLE"
            for r in results
        )

        complete = len(results) == 100

        summary = {
            "scenario": scenario,
            "packets_requested": 100,
            "packets_recorded": len(results),
            "measurement_complete": complete,
            "failure_confirmed": failure_confirmed,
            "successful": successful,
            "timeouts": timeouts,
            "unreachable": unreachable,
            "failed_pings": len(results) - successful,
            "packet_loss_percent": (
                round(
                    (100 - successful) / 100 * 100,
                    2
                )
                if complete else None
            ),
            "failure_requested_at_seconds": failure_time,
            "recovery_time_seconds": None,
            "detection_time_seconds": None
        }

        if failure_confirmed:

            after_failure = [
                r for r in results
                if r["elapsed_seconds"] >= failure_time
            ]

            if scenario == "link_failure":

                recovered = next(
                    (
                        r for r in after_failure
                        if r["status"] == "SUCCESS"
                        and str(r["ttl"]) == "61"
                    ),
                    None
                )

                if recovered:
                    summary["recovery_time_seconds"] = round(
                        recovered["elapsed_seconds"]
                        - failure_time,
                        3
                    )

            elif scenario == "router_failure":

                detected = next(
                    (
                        r for r in after_failure
                        if r["status"] == "UNREACHABLE"
                    ),
                    None
                )

                if detected:
                    summary["detection_time_seconds"] = round(
                        detected["elapsed_seconds"]
                        - failure_time,
                        3
                    )

        # Save the experiment summary.
        (folder / "summary.json").write_text(
            json.dumps(summary, indent=4),
            encoding="utf-8"
        )

        print("\n--- EXPERIMENT SUMMARY ---")

        for key, value in summary.items():
            print(f"{key}: {value}")

        # Collect routing evidence while failure is active.
        if failure_confirmed:
            collect_state(
                scenario,
                folder / "during_failure"
            )

    finally:

        # Always attempt restoration, even after an error.
        if failure_attempted:

            print("\n--- RESTORING NETWORK ---")

            if scenario == "link_failure":
                set_link(pid, "R1", "R2", False)

            elif scenario == "router_failure":
                set_router(pid, "R2", "start")

            print("Waiting for network restoration...")

            restored = False
            deadline = time.monotonic() + 180

            while time.monotonic() < deadline:

                time.sleep(10)

                replies = measure_ping(
                    "PC1", "192.168.20.10", 3
                )

                if (
                    len(replies) == 3
                    and all(
                        r["status"] == "SUCCESS"
                        and str(r["ttl"]) == "62"
                        for r in replies
                    )
                ):
                    restored = True
                    break

            if restored:

                print("Normal connectivity restored.")

                collect_state(
                    "restored",
                    folder / "after_restore"
                )

            else:

                print(
                    "WARNING: Restoration not verified. "
                    "Check GNS3 manually."
                )

            (folder / "restoration_status.txt").write_text(
                f"Normal connectivity verified: {restored}\n",
                encoding="utf-8"
            )

    print(f"\nResults saved to: {folder}")


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Automated network failure simulation"
    )

    parser.add_argument(
        "scenario",
        choices=[
            "link_failure",
            "router_failure"
        ]
    )

    args = parser.parse_args()

    run_scenario(args.scenario)
