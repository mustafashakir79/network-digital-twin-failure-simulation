# Network Digital Twin and Failure Simulation

Can a Python model predict whether PC1 can still reach PC3 after a failure? This semester project compares a NetworkX model with a Cisco IOS lab in GNS3. The model correctly predicted reachability in all three tested conditions.

![NetworkX model before and after removing the direct link](screenshots/twin_topology.png)

## How the twin works

Three Cisco c7200 routers form a triangle. Switch1 connects PC1 and PC2 to R1. Switch2 connects PC3 and PC4 to R2. R3 provides an alternate path between the routers, but only R2 connects the destination LAN.

Python builds a weighted graph from [topology data](scripts/topology_data.py). Requests reads GNS3 nodes and links through the REST API for the synchronization check. The model removes a link or router to predict the new path. Netmiko collects IOS state, and VPCS supplies ping observations. The comparison uses R1's next hop, OSPF metric and TTL to infer the path. Matplotlib plots the measurements.

| Network | Addresses |
|---|---|
| LAN 1, 192.168.10.0/24 | R1 .1, PC1 .10, PC2 .11 |
| LAN 2, 192.168.20.0/24 | R2 .1, PC3 .10, PC4 .11 |
| 10.0.12.0/30 | R1 .1, R2 .2 |
| 10.0.13.0/30 | R1 .1, R3 .2 |
| 10.0.23.0/30 | R2 .1, R3 .2 |

OSPF uses process 1 in area 0. R1's router links cost 1. Hello, dead, wait and retransmit intervals are 10, 40, 40 and 5 seconds respectively.

![R2 has two FULL neighbours and a route to LAN 1](screenshots/01_R2_ospf_neighbors.png)

## Run the project

From the repository root in Windows PowerShell, create a Python environment and run the offline model.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/twin_model.py
```

The following commands regenerate mappings, predictions, diagrams and router configurations. Save any local edits first.

```powershell
python scripts/make_mapping.py
python scripts/predict_scenarios.py
python scripts/draw_topology.py
python scripts/gen_configs.py
```

For live checks, open an isolated GNS3 lab. Supply your own licensed IOS image. Match the [device names](results/mapping_devices.csv) and [ports](results/mapping_links.csv), apply the router files in `configs/` and set each VPCS gateway to its local router. For example, on PC1 run `ip 192.168.10.10/24 192.168.10.1`.

Copy `local_settings.example.json` to `local_settings.json` if missing. Enter the GNS3 host, port, project name and login locally. Use a trusted lab network and close competing console sessions.

```powershell
python scripts/gns3_check.py
python scripts/check_sync.py
```

**Lab only.** Each command below changes the running topology. Run one scenario at a time and confirm restoration before the next trial. Neither is needed to review the saved results.

```powershell
python scripts/run_scenario.py link_failure
python scripts/run_scenario.py router_failure
```

Run `python scripts/compare_results.py` to generate a new comparison from the two recorded runs named in the script. It does not automatically select newer trials.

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

The automated link trial lost 42 pings. Mean latency for successful replies rose from 66.901 to 100.917 ms (+50.85%). With R2 stopped, 41 requests timed out and 49 returned Destination Host Unreachable. Connectivity did not recover while R2 was down.

![Loss across four trials](results/comparison/20261223_013719_761771/graphs/packet_loss.png)
![Latency before and after rerouting](results/comparison/20261223_013719_761771/graphs/latency_comparison.png)

See the [final tables and six graphs](results/comparison/20261223_013719_761771), [manual timing notes](results/timing_measurement.txt) and [evidence index](docs/evidence.md). Phase 10 verified all four packet intervals separately. The link capture shows 56 replies, while VPCS reports 52. The original comparison retains the console result.

## Files and limitations

- `scripts/` contains the model, lab control and analysis. `configs/` contains the IOS templates.
- `results/` separates baseline, manual failures, automation and comparison. `screenshots/` holds selected figures. Raw captures stay local in the experiment folders and `wireshark/`.
- `docs/` contains the index and [Phase 10 completion report](docs/Phase_10_Completion_Report.pdf).

This student prototype predicts paths and reachability. It cannot predict exact recovery time. Manual and automated trials were separate. Python timestamps reflect console observations. The cause of timing differences is unknown. Emulated latency may differ from physical hardware. R3 occasionally had Netmiko console errors, and the optional R3 failure was untested.

The alternate path protected PC1 against loss of the direct link. It could not replace the only router serving PC3.

