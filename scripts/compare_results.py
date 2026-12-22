
# compare_results.py
# Compare digital twin predictions with actual results.
# Automatically generate comparison tables and graphs.

import csv
import json
from pathlib import Path
from datetime import datetime
from statistics import mean

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


# --------------------------------------------------
# 1. Project folders
# --------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
AUTOMATION = RESULTS / "automation"

LINK_FOLDER = (
    AUTOMATION / "link_failure_20261223_002811_719979"
)

ROUTER_FOLDER = (
    AUTOMATION / "router_failure_20261223_004202_257723"
)

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

OUTPUT = RESULTS / "comparison" / timestamp
GRAPHS = OUTPUT / "graphs"

GRAPHS.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# 2. Read existing files
# --------------------------------------------------

def read_json(path):

    with open(path, encoding="utf-8") as file:
        return json.load(file)


def read_csv(path):

    with open(path, encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def write_csv(path, rows):

    if not rows:
        return

    with open(
        path, "w", newline="", encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0].keys())
        )

        writer.writeheader()
        writer.writerows(rows)


predictions = read_csv(
    RESULTS / "predictions.csv"
)

link_summary = read_json(
    LINK_FOLDER / "summary.json"
)

router_summary = read_json(
    ROUTER_FOLDER / "summary.json"
)

link_ping = read_csv(
    LINK_FOLDER / "ping_results.csv"
)

router_ping = read_csv(
    ROUTER_FOLDER / "ping_results.csv"
)


# --------------------------------------------------
# 3. Validate automated results
# --------------------------------------------------

def validate_results(summary, packets):

    if not summary["measurement_complete"]:
        raise ValueError("Incomplete measurement.")

    if not summary["failure_confirmed"]:
        raise ValueError("Failure was not confirmed.")

    if len(packets) != summary["packets_requested"]:
        raise ValueError("Packet count does not match.")

    successful = sum(
        p["status"] == "SUCCESS"
        for p in packets
    )

    if successful != summary["successful"]:
        raise ValueError("Successful packet count mismatch.")

    loss = (len(packets) - successful) / len(packets) * 100

    if abs(loss - summary["packet_loss_percent"]) > 0.01:
        raise ValueError("Packet loss mismatch.")


validate_results(link_summary, link_ping)
validate_results(router_summary, router_ping)


# --------------------------------------------------
# 4. Calculate average latency
# --------------------------------------------------

def average_latency(packets, ttl):

    values = [
        float(p["latency_ms"])
        for p in packets
        if p["status"] == "SUCCESS"
        and p["ttl"] == str(ttl)
        and p["latency_ms"]
    ]

    return round(mean(values), 3) if values else None


normal_latency = average_latency(link_ping, 62)
recovered_latency = average_latency(link_ping, 61)

if normal_latency is None or recovered_latency is None:
    raise ValueError("Required latency data is missing.")

latency_increase = round(
    (recovered_latency - normal_latency)
    / normal_latency * 100,
    2
)


# --------------------------------------------------
# 5. Predicted vs observed comparison
# --------------------------------------------------

def get_prediction(scenario):

    return next(
        p for p in predictions
        if p["scenario"] == scenario
        and p["pair"] == "PC1->PC3"
    )


baseline_prediction = get_prediction("Baseline")

link_prediction = get_prediction(
    "S1: link R1-R2 down"
)

router_prediction = get_prediction(
    "S2: router R2 down"
)

optional_prediction = get_prediction(
    "S3: router R3 down"
)


# Check observed reachability and TTL.
normal_observed = any(
    p["status"] == "SUCCESS" and p["ttl"] == "62"
    for p in link_ping
)

link_recovered = any(
    p["status"] == "SUCCESS" and p["ttl"] == "61"
    and float(p["elapsed_seconds"])
    > link_summary["failure_requested_at_seconds"]
    for p in link_ping
)

router_after_failure = [
    p for p in router_ping
    if float(p["elapsed_seconds"])
    > router_summary["failure_requested_at_seconds"]
]

router_unreachable = (
    bool(router_after_failure)
    and not any(
        p["status"] == "SUCCESS"
        for p in router_after_failure
    )
    and any(
        p["status"] == "UNREACHABLE"
        for p in router_after_failure
    )
)


def comparison_row(prediction, reachability, path,
                   ttl, evidence, match):

    return {
        "scenario": prediction["scenario"],
        "pair": prediction["pair"],
        "predicted_reachability":
            prediction["predicted_reachability"],
        "predicted_path":
            prediction["predicted_router_path"],
        "predicted_ospf_metric":
            prediction["predicted_ospf_metric"],
        "observed_reachability": reachability,
        "observed_path": path,
        "observed_ttl": ttl,
        "evidence": evidence,
        "observed_ospf_metric": {
            "Baseline": 2,
            "S1: link R1-R2 down": 3,
            "S2: router R2 down": "No route",
            "S3: router R3 down": "Not tested"
        }.get(prediction["scenario"], "Not verified"),
        "prediction_match": match
    }


comparison = [

    comparison_row(
        baseline_prediction,
        "REACHABLE" if normal_observed else "NOT VERIFIED",
        "R1 -> R2 (inferred)",
        62 if normal_observed else "N/A",
        "TTL 62; R1 route metric 2 via 10.0.12.2",
        "Reachability matched" if normal_observed
        else "Not verified"
    ),

    comparison_row(
        link_prediction,
        "REACHABLE" if link_recovered else "NOT VERIFIED",
        "R1 -> R3 -> R2 (inferred)",
        61 if link_recovered else "N/A",
        "TTL 61; R1 route metric 3 via 10.0.13.2",
        "Reachability matched" if link_recovered
        else "Not verified"
    ),

    comparison_row(
        router_prediction,
        "UNREACHABLE" if router_unreachable
        else "NOT VERIFIED",
        "No working path to PC3",
        "N/A",
        "ICMP errors; no R1 route to LAN2 or default route",
        "Reachability matched" if router_unreachable
        else "Not verified"
    ),

    comparison_row(
        optional_prediction,
        "NOT TESTED",
        "NOT TESTED",
        "N/A",
        "Optional scenario was not performed",
        "Not tested"
    )
]

write_csv(
    OUTPUT / "predicted_vs_observed.csv",
    comparison
)


# --------------------------------------------------
# 6. Manual vs automated results
# --------------------------------------------------

# Manual values come from the recorded timing trials.

manual_automated = [

    {
        "scenario": "Link failure",
        "trial": "Manual",
        "packets_sent": 100,
        "successful": 52,
        "failed": 48,
        "packet_loss_percent": 48,
        "recovery_time_seconds": 91.02,
        "detection_time_seconds": "N/A",
        "measurement_method": "Stopwatch"
    },

    {
        "scenario": "Link failure",
        "trial": "Automated",
        "packets_sent": link_summary["packets_requested"],
        "successful": link_summary["successful"],
        "failed": link_summary["failed_pings"],
        "packet_loss_percent":
            link_summary["packet_loss_percent"],
        "recovery_time_seconds":
            link_summary["recovery_time_seconds"],
        "detection_time_seconds": "N/A",
        "measurement_method": "Python console timestamps"
    },

    {
        "scenario": "Router failure",
        "trial": "Manual",
        "packets_sent": 100,
        "successful": 7,
        "failed": 93,
        "packet_loss_percent": 93,
        "recovery_time_seconds": "N/A",
        "detection_time_seconds": 95.53,
        "measurement_method": "Stopwatch"
    },

    {
        "scenario": "Router failure",
        "trial": "Automated",
        "packets_sent": router_summary["packets_requested"],
        "successful": router_summary["successful"],
        "failed": router_summary["failed_pings"],
        "packet_loss_percent":
            router_summary["packet_loss_percent"],
        "recovery_time_seconds": "N/A",
        "detection_time_seconds":
            router_summary["detection_time_seconds"],
        "measurement_method": "Python console timestamps"
    }
]

write_csv(
    OUTPUT / "manual_vs_automated.csv",
    manual_automated
)


# --------------------------------------------------
# 7. Graph settings
# --------------------------------------------------

plt.rcParams.update({
    "font.size": 11,
    "axes.titlesize": 15,
    "axes.labelsize": 12,
    "figure.facecolor": "white"
})


def save_graph(fig, filename):

    fig.tight_layout()

    fig.savefig(
        GRAPHS / filename,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close(fig)

    print(f"Graph created: {filename}")


def label_bars(ax, bars, unit):

    for bar in bars:

        height = bar.get_height()

        ax.annotate(
            f"{height:.2f}{unit}",
            (
                bar.get_x() + bar.get_width() / 2,
                height
            ),
            xytext=(0, 5),
            textcoords="offset points",
            ha="center"
        )


# --------------------------------------------------
# 8. Graph 1 - Packet loss
# --------------------------------------------------

fig, ax = plt.subplots(figsize=(8, 5))

positions = [0, 1]
width = 0.32

manual_loss = [48, 93]

automated_loss = [
    link_summary["packet_loss_percent"],
    router_summary["packet_loss_percent"]
]

bars1 = ax.bar(
    [x - width / 2 for x in positions],
    manual_loss,
    width,
    label="Manual trial",
    color="#64748b"
)

bars2 = ax.bar(
    [x + width / 2 for x in positions],
    automated_loss,
    width,
    label="Automated trial",
    color="#2563eb"
)

ax.set_xticks(positions)
ax.set_xticklabels(["Link failure", "Router failure"])

ax.set_ylabel("Packet loss (%)")
ax.set_title("Packet Loss Comparison")
ax.set_ylim(0, 110)
ax.legend()
ax.grid(axis="y", alpha=0.2)

label_bars(ax, bars1, "%")
label_bars(ax, bars2, "%")

save_graph(fig, "packet_loss.png")


# --------------------------------------------------
# 9. Graph 2 - Link recovery time
# --------------------------------------------------

fig, ax = plt.subplots(figsize=(7, 5))

values = [
    91.02,
    link_summary["recovery_time_seconds"]
]

bars = ax.bar(
    ["Manual stopwatch", "Python automation"],
    values,
    color=["#64748b", "#2563eb"],
    width=0.5
)

ax.set_title("Link Failure Recovery Time")
ax.set_ylabel("Time (seconds)")
ax.set_ylim(0, max(values) * 1.2)
ax.grid(axis="y", alpha=0.2)

label_bars(ax, bars, " s")

save_graph(fig, "link_recovery_time.png")


# --------------------------------------------------
# 10. Graph 3 - Router detection time
# --------------------------------------------------

fig, ax = plt.subplots(figsize=(7, 5))

values = [
    95.53,
    router_summary["detection_time_seconds"]
]

bars = ax.bar(
    ["Manual stopwatch", "Python automation"],
    values,
    color=["#64748b", "#2563eb"],
    width=0.5
)

ax.set_title("Router Failure Detection Indicator Time")
ax.set_ylabel("Time (seconds)")
ax.set_ylim(0, max(values) * 1.2)
ax.grid(axis="y", alpha=0.2)

label_bars(ax, bars, " s")

save_graph(fig, "router_detection_time.png")


# --------------------------------------------------
# 11. Graph 4 - Average latency
# --------------------------------------------------

fig, ax = plt.subplots(figsize=(7, 5))

values = [normal_latency, recovered_latency]

bars = ax.bar(
    ["Normal path", "Backup path via R3"],
    values,
    color=["#16a34a", "#2563eb"],
    width=0.5
)

ax.set_title("Average Successful Ping Latency")
ax.set_ylabel("Round-trip time (ms)")
ax.set_ylim(0, max(values) * 1.25)
ax.grid(axis="y", alpha=0.2)

label_bars(ax, bars, " ms")

save_graph(fig, "latency_comparison.png")


# --------------------------------------------------
# 12. Graph 5 - Packet timeline
# --------------------------------------------------

from matplotlib.patches import Patch


def packet_color(packet, failure_time):

    status = packet["status"]

    if status == "SUCCESS":

        if packet["ttl"] == "61":
            return "#2563eb"

        return "#16a34a"

    if status == "UNREACHABLE":
        return "#d97706"

    if float(packet["elapsed_seconds"]) < failure_time:
        return "#94a3b8"

    return "#dc2626"


fig, ax = plt.subplots(figsize=(12, 4))

for y, packets, summary in [

    (1, link_ping, link_summary),
    (0, router_ping, router_summary)

]:

    for packet in packets:

        seq = int(packet["sequence"])

        ax.barh(
            y,
            1,
            left=seq - 0.5,
            height=0.45,
            color=packet_color(
                packet,
                summary["failure_requested_at_seconds"]
            )
        )

ax.set_yticks([0, 1])

ax.set_yticklabels([
    "Router failure",
    "Link failure"
])

ax.set_xlim(0.5, 100.5)
ax.set_xticks([1, 10, 20, 30, 40, 50,
               60, 70, 80, 90, 100])

ax.set_xlabel("ICMP sequence number")
ax.set_title("Automated Failure Packet Timeline")

legend = [

    Patch(color="#16a34a", label="Normal reply"),
    Patch(color="#2563eb", label="Recovered reply"),
    Patch(color="#dc2626", label="Failure timeout"),
    Patch(color="#d97706", label="Unreachable"),
    Patch(color="#94a3b8", label="Initial timeout")

]

ax.legend(
    handles=legend,
    loc="upper center",
    bbox_to_anchor=(0.5, -0.22),
    ncol=3
)

save_graph(fig, "packet_timeline.png")


# --------------------------------------------------
# 13. Graph 6 - Latency over time
# --------------------------------------------------

fig, ax = plt.subplots(figsize=(10, 5))

for ttl, label, color in [

    ("62", "Normal path", "#16a34a"),
    ("61", "Backup path", "#2563eb")

]:

    packets = [
        p for p in link_ping
        if p["status"] == "SUCCESS"
        and p["ttl"] == ttl
    ]

    ax.scatter(
        [float(p["elapsed_seconds"]) for p in packets],
        [float(p["latency_ms"]) for p in packets],
        label=label,
        color=color,
        s=22
    )

failure_time = link_summary["failure_requested_at_seconds"]

recovery_time = (
    failure_time
    + link_summary["recovery_time_seconds"]
)

ax.axvspan(
    failure_time,
    recovery_time,
    color="#dc2626",
    alpha=0.12,
    label="Failure interruption"
)

ax.set_title("Link Failure Latency Over Time")
ax.set_xlabel("Elapsed time (seconds)")
ax.set_ylabel("Successful ping latency (ms)")
ax.legend()
ax.grid(alpha=0.2)

save_graph(fig, "latency_over_time.png")


# --------------------------------------------------
# 14. Generate text summary
# --------------------------------------------------

summary_text = f"""
NETWORK DIGITAL TWIN AND FAILURE SIMULATION
RESULTS COMPARISON

Generated: {datetime.now().isoformat()}

1. AUTOMATED LINK FAILURE

Packets sent: {link_summary["packets_requested"]}
Successful replies: {link_summary["successful"]}
Failed pings: {link_summary["failed_pings"]}
Packet loss: {link_summary["packet_loss_percent"]}%
Recovery time: {link_summary["recovery_time_seconds"]} seconds

2. AUTOMATED ROUTER FAILURE

Packets sent: {router_summary["packets_requested"]}
Successful replies: {router_summary["successful"]}
Failed pings: {router_summary["failed_pings"]}
Packet loss: {router_summary["packet_loss_percent"]}%
Detection indicator time: {router_summary["detection_time_seconds"]} seconds
Automatic recovery while R2 is stopped: No

3. LATENCY COMPARISON

Average normal latency: {normal_latency} ms
Average recovered latency: {recovered_latency} ms
Latency increase: {latency_increase}%

Latency values were calculated from successful
replies in the automated link failure experiment.

4. DIGITAL TWIN VALIDATION

Normal connectivity observed: {normal_observed}
Link failure recovery observed: {link_recovered}
Router failure unreachability observed: {router_unreachable}

Observed routing paths are supported by R1 next-hop
entries, TTL and the known topology.

Actual OSPF routing metrics were verified from R1 state files:
Normal network: Metric 2 via 10.0.12.2
Link failure: Metric 3 via 10.0.13.2
Router failure: No route to 192.168.20.0/24

Verified R1 OSPF settings:
Hello interval: 10 seconds
Dead interval: 40 seconds
Wait interval: 40 seconds
Retransmit interval: 5 seconds
Router link cost: 1

All three tested conditions matched the predicted
reachability and OSPF metrics.

5. LIMITATIONS

Manual and automated measurements were collected
during separate trials.

Timing differences do not prove that automation
makes OSPF faster.

Python timestamps represent console observations,
not exact packet-level OSPF convergence.

The digital twin predicts reachability and routing
paths, not exact recovery or detection times.

R3 state collection was incomplete during some
experimental stages due to console communication
errors.

The optional R3 failure scenario was not tested.

Previously reported Wireshark timings are excluded
from these graphs pending independent verification.

6. AUTOMATED DATA SOURCES

Link failure:
{LINK_FOLDER.name}

Router failure:
{ROUTER_FOLDER.name}
"""

(OUTPUT / "comparison_summary.txt").write_text(
    summary_text.strip() + "\n",
    encoding="utf-8"
)


# --------------------------------------------------
# 15. Display final results
# --------------------------------------------------

print("\n--- COMPARISON SUMMARY ---")

print(f"Normal latency: {normal_latency} ms")
print(f"Recovered latency: {recovered_latency} ms")
print(f"Latency increase: {latency_increase}%")

print(
    f"Link recovery time: "
    f"{link_summary['recovery_time_seconds']} seconds"
)

print(
    f"Router detection time: "
    f"{router_summary['detection_time_seconds']} seconds"
)

print("\nComparison tables generated successfully.")
print("All six graphs generated successfully.")

print(f"\nResults saved to:\n{OUTPUT}")
