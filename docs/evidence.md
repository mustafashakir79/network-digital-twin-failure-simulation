# Evidence index

Paths start at the project root. Raw captures and private figures are available only in the local collection. The private archive is beside the project under `Phase10_private/archive/`.

| File | Description | Suggested caption | Use |
|---|---|---|---|
| screenshots/twin_topology.png | NetworkX diagrams | Removing R1–R2 leaves a path through R3. | GitHub |
| screenshots/01_R2_ospf_neighbors.png | R2 routing table | Both OSPF neighbours have reached FULL state. | GitHub |
| screenshots/02_PC1_replies_and_timeouts.png | VPCS ping | TTL 62 replies give way to timeouts at sequence 16. | Report |
| screenshots/03_destination_host_unreachable.png | Router errors | R1 returns ICMP type 3, code 1. | Presentation |
| screenshots/04_automated_R2_stop.png | Local automation log | Replies stop after the script stops R2. | Report |
| screenshots/05_router_failure_summary.png | Local measurement summary | The automated trial recorded 90 failed pings. | Report |
| results/baseline/wireshark_ospf_hello.png | Decoded Hello | R2 lists R1 as an active neighbour in area 0. | Presentation |
| Archive / gns3_topology_private.png | GNS3 canvas | Three routers connect two switched LANs. | Presentation after hiding server details |
| Archive / baseline.png | Pre-failure console | PC1 reaches PC3 before injection. | Report |
| Archive / restoration.png | Post-trial check | Replies resume after restoration. | Report |
| Archive / comparison.png | Earlier analysis | Python generates six comparison graphs. | Presentation |
| results/baseline/ospf_baseline_R1-R2.pcapng | 18 Hello packets | OSPF neighbours exchange periodic Hellos. | Report |
| wireshark/ospf_adjacency_R1-R2.pcapng | OSPF types 1–5 | Database descriptions, requests, updates and acknowledgements accompany Hellos. | Presentation |
| results/failure1_link/failure1_recovery_capture.pcapng | Echo requests and replies | Echo replies resume at sequence 64. | Report |
| results/failure2_router/failure2_detection_capture.pcapng | ICMP errors | R1 reports host unreachable at sequence 57. | Report |

## Independent TShark check

Using frame times relative to capture start, subtract the starting frame time from the ending frame time. Match PC1 requests to PC3 replies by sequence number.

| Event | Last reply | First unanswered request | End | From reply | From request |
|---|---|---|---|---:|---:|
| Link recovery | #45 at 85.043858 | #46 at 86.060366 | Reply #96 at 174.955321 | 89.911463 s | 88.894955 s |
| Router detection | #20 at 49.573068 | #21 at 50.588861 | Host unreachable #76 at 149.338014 | 99.764946 s | 98.749153 s |

All four intervals match the original records. The router endpoint is an error indication. Neither interval directly measures the OSPF timer. The link trace contains 100 requests and 56 replies, including delayed replies. VPCS recorded 48% loss (52 successes). The reason for the difference is unresolved. The router trace contains 100 requests, seven replies and 44 host-unreachable messages. The automated runs are separate trials.

For figures use [the final graphs](../results/comparison/20261223_013719_761771/graphs). Use packet_loss.png and latency_comparison.png on GitHub, packet_timeline.png and latency_over_time.png in the report, and link_recovery_time.png and router_detection_time.png as separate presentation figures.

