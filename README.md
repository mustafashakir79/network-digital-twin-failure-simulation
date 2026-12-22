# Network Digital Twin and Failure Simulation

**A Computer Networks lab in GNS3 with Cisco IOS, Wireshark and Python automation**

Can PC1 still reach PC3 if the direct router link fails? In this lab, OSPF found a backup path through R3. When R2 itself stopped, PC3 lost its only gateway to the other LAN. We used IOS routing tables and Wireshark captures to explain the difference, then checked the results against a Python digital twin.

![GNS3 lab showing three Cisco routers, two Ethernet switches and four VPCS hosts with interface addresses](docs/gns3_topology.png)

[Wireshark analysis](#wireshark-analysis) · [Results](#pc1-to-pc3-results) · [Python setup](#python-setup) · [Evidence index](docs/evidence.md)

## Build the GNS3 lab

To review the evidence, open the [baseline records](results/baseline) or [comparison graphs](results/comparison/20261223_013719_761771/graphs). To run only the model, skip to Python setup.

1. Create an isolated GNS3 project. Use three Cisco c7200 routers with Dynamips, two Ethernet switches and four VPCS hosts. Supply your own licensed IOS image. The live scripts target the GNS3 2.2 HTTP API v2.
2. Match the [device names](results/mapping_devices.csv) and [interface connections](results/mapping_links.csv). Switch1 serves PC1 and PC2. Switch2 serves PC3 and PC4.
3. Apply the [R1](configs/R1.cfg), [R2](configs/R2.cfg) and [R3](configs/R3.cfg) templates through the IOS consoles. Compare them with the saved running configurations in the baseline folder. The recorded lab used point-to-point OSPF and cost 1 on router links. Check those settings with `show ip ospf interface` before comparing metrics.

| Network | Addresses |
|---|---|
| LAN 1, 192.168.10.0/24 | R1 .1, PC1 .10, PC2 .11 |
| LAN 2, 192.168.20.0/24 | R2 .1, PC3 .10, PC4 .11 |
| 10.0.12.0/30 | R1 .1, R2 .2 |
| 10.0.13.0/30 | R1 .1, R3 .2 |
| 10.0.23.0/30 | R2 .1, R3 .2 |

Run the matching command in each VPCS console. The gateway is the router on that PC’s LAN.

| Host | VPCS command |
|---|---|
| PC1 | `ip 192.168.10.10/24 192.168.10.1` |
| PC2 | `ip 192.168.10.11/24 192.168.10.1` |
| PC3 | `ip 192.168.20.10/24 192.168.20.1` |
| PC4 | `ip 192.168.20.11/24 192.168.20.1` |

### Check Cisco IOS and OSPF

The routers use OSPF process 1 in area 0. R1 advertises LAN 1 through a passive LAN interface, so it does not send Hellos to PCs. Its Hello, dead, wait and retransmit intervals were 10, 40, 40 and 5 seconds. These timers serve different purposes and cannot be added to predict recovery time.

```text
show ip interface brief
show ip ospf neighbor
show ip route ospf
show ip ospf interface
```

Check that the connected interfaces are up and that each router has two FULL neighbours. On PC1, run `ping 192.168.20.10 -c 5` and `trace 192.168.20.10`. The [baseline trace](results/baseline/PC1_to_PC3_trace.txt) shows R1 followed by R2.

![R2 interfaces, FULL neighbours and OSPF routes](screenshots/01_R2_ospf_neighbors.png)

### Two failures in the same topology

**Direct link suspended.** R1 lost its adjacency with R2 but retained R3. Compare the [baseline](results/baseline/R1_show.txt) and [backup route](results/failure1_link/R1_route_after.txt). The first number in brackets is administrative distance. The second is OSPF cost.

```text
Before   O 192.168.20.0/24 [110/2] via 10.0.12.2
After    O 192.168.20.0/24 [110/3] via 10.0.13.2
```

**R2 stopped after restoring the direct link.** R1 had [no route to LAN 2](results/failure2_router/R1_route_after.txt) and no default route. [All five local pings to PC2](results/failure2_router/PC1_to_PC2_ping_LAN1_still_works.txt) still worked. R2 had to restart for PC3 to become reachable again.

## Wireshark analysis

**On R1–R2**, the display filter `ospf` isolates routing traffic. The baseline capture contained 18 Hello packets. A separate adjacency capture showed Hellos, Database Descriptions, Link State Requests, Updates and Acknowledgements. The decoded Hello below identifies R2 as the sender and R1 as an active neighbour.

![Wireshark OSPF Hello from 2.2.2.2 listing 1.1.1.1](results/baseline/wireshark_ospf_hello.png)

**On R1–Switch1**, traffic stays visible even after the direct path goes down. Filter with `icmp` and match sequence numbers. Type 8 is an Echo Request, type 0 is an Echo Reply, and `icmp.type == 3 && icmp.code == 1` identifies a host unreachable error. A timeout appears in VPCS when no reply arrives in time.

| Capture endpoint | Last reply | First missed request | End frame | From last reply | From first miss |
|---|---:|---:|---:|---:|---:|
| Link recovered | 45 | 46 | 96, reply to ping 64 | 89.911463 s | 88.894955 s |
| R2 down | 20 | 21 | 76, error from R1 | 99.764946 s | 98.749153 s |

TShark verified these intervals from frame timestamps. For example, the reply gap was 174.955321 − 85.043858 = 89.911463 seconds. The router interval ends at an error while PC3 is still unreachable. See the [frame times and capture names](docs/evidence.md). Raw captures remain local because they contain machine metadata.

## PC1 to PC3 results

| Condition | Twin prediction | Observed evidence |
|---|---|---|
| Normal | R1 → R2 | Metric 2 via 10.0.12.2, TTL 62 |
| R1–R2 suspended | R1 → R3 → R2 | Metric 3 via 10.0.13.2, TTL 61 after recovery |
| R2 stopped | Unreachable | No route to LAN 2 and ICMP host unreachable |

| Trial (100 pings each) | Replies | Loss | Link recovery | Router detection indicator |
|---|---:|---:|---:|---:|
| Manual link | 52 | 48% | 91.02 s | — |
| Automated link | 58 | 42% | 85.698 s | — |
| Manual router | 7 | 93% | — | 95.53 s |
| Automated router | 10 | 90% | — | 79.600 s |

The automated link trial lost 42 pings. Mean round-trip time for successful replies rose from 66.901 to 100.917 ms (+50.85%). The automated router trial had 41 timeouts and 49 unreachable errors. Two timeouts preceded the stop request. The 90% loss figure covers the full run.

The manual link capture shows 56 replies while VPCS counted 52 successes. The cause is unresolved. The comparison uses VPCS for loss and keeps the packet timings separate from stopwatch and Python timings.

![Loss across four trials](results/comparison/20261223_013719_761771/graphs/packet_loss.png)
![Latency before and after rerouting](results/comparison/20261223_013719_761771/graphs/latency_comparison.png)

[Final tables and six graphs](results/comparison/20261223_013719_761771) · [Manual timing notes](results/timing_measurement.txt) · [ICMP error screenshot](screenshots/03_destination_host_unreachable.png)

## Python setup

### Offline simulation

Clone the private repository with an authorized account, then run these commands in PowerShell. If you already have the project, start in its root directory and skip the first two lines.

```powershell
git clone https://github.com/mustafashakir79/network-digital-twin-failure-simulation.git
cd network-digital-twin-failure-simulation
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/twin_model.py
```

Expect the baseline PC1–PC3 path to show R1 → R2, link cost 1 and OSPF metric 2. This step runs without GNS3. [NetworkX](scripts/twin_model.py) builds a weighted graph from the [topology data](scripts/topology_data.py). The model removes a link or router from a copy, finds the lowest-cost path and adds the destination LAN cost. It predicts reachability and route cost. GNS3 supplies the actual packet and timing observations.

![Python twin with and without the R1–R2 link](screenshots/twin_topology.png)

The following commands regenerate mappings, predictions, diagrams and router configurations. Save any local edits first.

```powershell
python scripts/make_mapping.py
python scripts/predict_scenarios.py
python scripts/draw_topology.py
python scripts/gen_configs.py
```

### Connect Python to GNS3

Start the configured lab and close competing console sessions. Keep the API on localhost or a trusted isolated network because the scripts use HTTP. Create a local settings file only if it does not already exist.

```powershell
if (!(Test-Path local_settings.json)) { Copy-Item local_settings.example.json local_settings.json }
```

Edit `local_settings.json` with the server host, port, exact project name and any required login. Keep it private. Requests reads GNS3 nodes and links through the REST API. Check the connection and look for `IN SYNC` before running a scenario.

```powershell
python scripts/gns3_check.py
python scripts/check_sync.py
```

### Automated failure trials

**These commands change the running lab.** Run one at a time. Confirm that the link or router has been restored and that PC1 can reach PC3 before the next run.

```powershell
python scripts/run_scenario.py link_failure
python scripts/run_scenario.py router_failure
```

The script requests the fault in GNS3, records VPCS ping output and uses Netmiko to collect IOS state. Look in `results/automation/` for each run’s `ping_results.csv` and `summary.json`. The Python timer starts at the change request and ends at a recovered TTL 61 reply or the first host unreachable error, depending on the scenario.

Run `python scripts/compare_results.py` to create tables and Matplotlib graphs from the [recorded link trial](results/automation/link_failure_20261223_002811_719979) and [recorded router trial](results/automation/router_failure_20261223_004202_257723). The script references those folders explicitly. It does not automatically select newer trials.

## Files and limitations

- `scripts/` contains the model, lab control and analysis. `configs/` contains the IOS templates.
- `results/` separates baseline, manual failures, automation and comparison. `screenshots/` holds selected figures. Raw captures stay local in the experiment folders and `wireshark/`.
- `docs/` contains the index and [Phase 10 completion report](docs/Phase_10_Completion_Report.pdf).

This student prototype predicts paths and reachability. It cannot predict exact recovery time. Manual and automated trials were separate. Python timestamps reflect console observations. The cause of timing differences is unknown. Emulated latency may differ from physical hardware. R3 occasionally had Netmiko console errors, and the optional R3 failure was untested.

The alternate path protected PC1 against loss of the direct link. It could not replace the only router serving PC3.
