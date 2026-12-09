# 4G LTE Simulation — Setup and Reproduction Guide

**Project:** 4G LTE Network Simulation Using srsRAN4G and ZeroMQ  
**Student:** Layal Jawabreh  
**University:** An-Najah National University

## 1. Environment and prerequisites

The experiments were performed in an Ubuntu virtual machine (Oracle VirtualBox) using srsRAN4G, ZeroMQ virtual RF, Linux network namespaces, `ping`, and `iperf3`. The recorded VM allocation was 3 vCPUs and approximately 4.8 GiB RAM.

Before reproducing the experiments:

- Install/build srsRAN4G with the ZeroMQ RF support needed by the supplied configuration files.
- Ensure `iperf3`, `iproute2` (the `ip` command), and `sudo` are available.
- Review the files in `../configurations/`, particularly `enb-lte-test.conf` and `ue-lte-test.conf`, and adjust absolute paths and ZeroMQ endpoint settings for the target machine.
- Check that the EPC/UE configuration permits successful authentication and attachment. Any required subscriber credentials must be provided securely, **not published in a public repository**.
- Verify the host's existing routes and interface addresses before adding networking rules.

**Path note:** The recorded commands use `/home/layal/srsRAN_4G` for the source tree and `/root/.config/srsran/` for two test configurations. These are paths from the original test environment, not portable defaults. Copy or reference the sanitized test configuration files in the appropriate location before running the programs.

## 2. Create the isolated UE network namespace

Run in an Ubuntu terminal:

```bash
sudo ip netns add lte-test
sudo ip netns exec lte-test ip link set lo up

sudo ip link add veth-host type veth peer name veth-lte
sudo ip link set veth-lte netns lte-test

sudo ip addr add 10.200.1.1/30 dev veth-host
sudo ip link set veth-host up

sudo ip netns exec lte-test ip addr add 10.200.1.2/30 dev veth-lte
sudo ip netns exec lte-test ip link set veth-lte up
```

The commands above assume that the namespace and veth interfaces do not already exist. On a rerun, inspect the current state first rather than blindly adding duplicates.

## 3. EPC interface setting

The original experiment recorded this command:

```bash
sudo sysctl -w net.ipv4.conf.srs_spgw_sgi.accept_local=1
```

**Order caution:** This setting only works after the `srs_spgw_sgi` interface exists. If the interface has not been created yet, start the EPC first, confirm the interface exists, and then apply the setting. Do not interpret an error from this command as proof that srsRAN failed to build.

## 4. Start the LTE components

Use separate terminal windows and keep the processes running.

**Terminal 1 — EPC**

```bash
cd ~/srsRAN_4G
sudo ./build/srsepc/src/srsepc
```

**Terminal 2 — eNodeB**

```bash
cd ~/srsRAN_4G
sudo ./build/srsenb/src/srsenb /root/.config/srsran/enb-lte-test.conf
```

**Terminal 3 — UE inside the namespace**

```bash
sudo ip netns exec lte-test /home/layal/srsRAN_4G/build/srsue/src/srsue /root/.config/srsran/ue-lte-test.conf
```

Check the output for successful UE attachment and the assigned UE address (`172.16.0.3` in the recorded run). The EPC gateway address in the recorded run was `172.16.0.1`.

## 5. Connectivity verification

**Terminal 4 — Ping**

```bash
sudo ip netns exec lte-test ping -I tun_srsue -c 5 172.16.0.1
```

The recorded experiment received all five replies (0% packet loss). Actual results may differ on a different VM.

## 6. Throughput experiments

**Terminal 5 — iperf3 server**

```bash
iperf3 -s -B 172.16.0.1
```

Keep the server running while issuing the client commands from another terminal. Confirm `172.16.0.1` is assigned in the namespace where the server starts.

**TCP uplink — 10 seconds**

```bash
sudo ip netns exec lte-test iperf3 -c 172.16.0.1 -B 172.16.0.3 -t 10
```

**TCP downlink — 10 seconds**

```bash
sudo ip netns exec lte-test iperf3 -c 172.16.0.1 -B 172.16.0.3 -R -t 10
```

**UDP uplink — offered load 5, 10, and 15 Mbps**

```bash
sudo ip netns exec lte-test iperf3 -c 172.16.0.1 -B 172.16.0.3 -u -b 5M -t 10
sudo ip netns exec lte-test iperf3 -c 172.16.0.1 -B 172.16.0.3 -u -b 10M -t 10
sudo ip netns exec lte-test iperf3 -c 172.16.0.1 -B 172.16.0.3 -u -b 15M -t 10
```

Run the commands individually. For the reported averages, the UDP uplink tests were repeated three times at each offered load. Record the **receiver** throughput, jitter, and packet loss rather than treating the sender bitrate as achieved throughput.

## 7. Recorded results (for comparison, not guaranteed outputs)

| Measurement | Recorded result |
|---|---:|
| UE attachment | Successful; UE IP 172.16.0.3 |
| Ping | 5/5 replies, 0% loss |
| TCP uplink (two runs) | 8.49 and 8.13 Mbps receiver throughput |
| TCP downlink (one run) | 13.80 Mbps receiver throughput |
| UDP uplink, 5 Mbps offered | 4.95 Mbps average received; 0% loss |
| UDP uplink, 10 Mbps offered | 8.27 Mbps average received; 13.9% loss |
| UDP uplink, 15 Mbps offered | 8.39 Mbps average received; 41.3% loss |

These measurements document the original environment; they are not a performance guarantee or proof that CPU load alone caused the measured packet loss.

## 8. Important limitations and safety checks

- The virtual RF link uses ZeroMQ, not a physical SDR or real-world radio channel.
- A single UE was evaluated in the recorded experiments.
- Do not use an ordinary host-loopback `iperf3` result as measured LTE throughput; the UE was isolated in a Linux network namespace to avoid this error.
- The namespace and veth configuration are runtime networking state and generally need to be set up again after a full VM reboot.
- Files may contain subscriber credentials, identifiers, or local machine details. Sanitize configurations before public upload, and do not publish `user_db.csv` or other authentication secrets.

## 9. Files supplied with the submission

- `../configurations/`: copied srsRAN configuration files, including test-specific eNodeB and UE configurations.
- `../scripts/startup-commands.txt`: the original recorded startup commands.
- `../scripts/host-network.txt` and `../scripts/namespace-network.txt`: recorded network information.
- `../experimental_results/`: terminal screenshots captured during the experiments.
- `../report/` and `../presentation/`: report and slide deck (folder names may differ in the submitted archive).

**Reproducibility note:** This guide documents the commands from the student's experiment. It is not a one-command automated installer; clean machines may require additional installation and configuration steps.
