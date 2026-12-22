
# measure_ping.py
# Automatically ping from PC1 and save results.

import socket
import time
import re
import csv
from pathlib import Path
from datetime import datetime

import gns3_api
import settings


# Find the console port of a PC.
def get_console_port(pc_name):

    pid = gns3_api.get_project_id()

    for node in gns3_api.get_nodes(pid):

        if node["name"] == pc_name:
            return node["console"]

    raise ValueError(f"{pc_name} not found")


# Send ping and collect results.
def measure_ping(pc_name, destination, count, on_result=None):

    port = get_console_port(pc_name)

    results = []
    buffer = ""

    print(f"Connecting to {pc_name}...")
    print(f"Console port: {port}")

    with socket.create_connection(
        (settings.GNS3_HOST, port),
        timeout=10
    ) as connection:

        connection.settimeout(1)

        # Clear existing console output.
        connection.sendall(b"\r\n")

        time.sleep(0.5)

        while True:
            try:
                data = connection.recv(4096)

                if not data:
                    break

            except socket.timeout:
                break

        # Send ping command.
        command = f"ping {destination} -c {count}"

        print(f"Running: {command}\n")

        start_time = time.monotonic()

        connection.sendall(
            (command + "\r\n").encode()
        )

        deadline = start_time + count * 5 + 30

        seen = set()

        while len(results) < count:

            if time.monotonic() > deadline:
                print("Measurement deadline reached.")
                break

            try:
                data = connection.recv(4096)

                if not data:
                    break

            except socket.timeout:
                continue

            buffer += data.decode(
                errors="ignore"
            )

            while "\n" in buffer:

                line, buffer = buffer.split("\n", 1)
                line = line.strip()

                if not line:
                    continue

                match = re.search(
                    r"icmp_seq=(\d+)", line
                )

                if not match:
                    continue

                seq = int(match.group(1))

                if seq in seen:
                    continue

                if "unreachable" in line.lower():
                    status = "UNREACHABLE"

                elif "timeout" in line.lower():
                    status = "TIMEOUT"

                elif "bytes from" in line:
                    status = "SUCCESS"

                else:
                    continue

                seen.add(seq)

                elapsed = round(
                    time.monotonic() - start_time, 3
                )

                ttl = re.search(
                    r"ttl=(\d+)", line
                )

                latency = re.search(
                    r"time=([\d.]+)\s*ms", line
                )

                result = {
                    "sequence": seq,
                    "elapsed_seconds": elapsed,
                    "status": status,
                    "ttl": ttl.group(1) if ttl else "",
                    "latency_ms": (
                        latency.group(1)
                        if latency else ""
                    )
                }

                results.append(result)

                print(
                    f"[{elapsed:.3f}s] {line}"
                )

                # Allow run_scenario.py to inject a failure
                # while the ping experiment is running.
                if on_result is not None:
                    on_result(result, start_time)

    return results


# Save results into a CSV file.
def save_results(results):

    folder = (
        Path(__file__).resolve().parent.parent
        / "results"
        / "automation"
    )

    folder.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    filename = folder / f"ping_{timestamp}.csv"

    with open(
        filename, "w", newline="", encoding="utf-8"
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

    print(f"\nResults saved to: {filename}")


# Main program.
if __name__ == "__main__":

    count = 10

    results = measure_ping(
        "PC1",
        "192.168.20.10",
        count
    )

    success = sum(
        r["status"] == "SUCCESS"
        for r in results
    )

    failed = len(results) - success

    print("\n--- PING SUMMARY ---")
    print("Requested:", count)
    print("Recorded:", len(results))
    print("Successful:", success)
    print("Failed:", failed)

    if len(results) == count:
        print(
            f"Packet loss: {failed / count * 100:.2f}%"
        )
    else:
        print("Incomplete measurement.")

    save_results(results)
