# 4G LTE Network Simulation Using srsRAN and ZeroMQ

**Student:** Layal Jawabreh  
**University:** An-Najah National University  
**Department:** Computer Science

## Project Overview

This project implements a virtual 4G LTE network using srsRAN4G and ZeroMQ without physical Software Defined Radio (SDR) hardware.

The simulation includes three main components:
- EPC (Evolved Packet Core)
- eNodeB (LTE Base Station)
- UE (User Equipment)

The project was implemented on Ubuntu using Oracle VirtualBox. Linux network namespaces were used to isolate UE traffic and enable meaningful end-to-end performance measurements.

## Technologies Used

- Ubuntu Linux
- Oracle VirtualBox
- srsRAN4G
- ZeroMQ
- Linux Network Namespaces
- iperf3
- Ping

## Experimental Results

| Metric | Result |
|---|---|
| UE Attachment | Successful |
| UE IP Address | 172.16.0.3 |
| Ping Packet Loss | 0% (5 packets) |
| TCP Uplink Average | 8.31 Mbps |
| TCP Downlink | 13.80 Mbps |
| UDP Throughput at 15 Mbps Offered Load | 8.39 Mbps |
| UDP Packet Loss at 15 Mbps Offered Load | 41.3% |

The UDP results are averages of three runs at each offered traffic load, except where otherwise indicated.

## Project Structure

- `report/` — Final IEEE-style project report.
- `presentation/` — Project presentation.
- `configurations/` — LTE configuration files.
- `scripts/` — Network configuration records and startup commands.
- `experimental_results/` — Terminal screenshots documenting the experiments.
- `setup_instructions/` — Setup instructions, if provided.

## How to Reproduce

1. Prepare an Ubuntu environment with srsRAN4G, ZeroMQ, and iperf3.
2. Review the configuration files and installation requirements.
3. Configure the EPC, eNodeB, and UE, including ZeroMQ virtual radio endpoints.
4. Establish network isolation using the provided namespace and networking instructions.
5. Start the LTE components and verify successful UE attachment.
6. Run connectivity and performance tests using ping and iperf3.

**Note:** Configuration files and commands may require environment-specific adjustments. The project files document the tested environment; they are not a fully automated installation.

## Conclusion

The project demonstrated that a functional 4G LTE network can be simulated without physical SDR hardware. Experimental measurements confirmed successful connectivity and identified throughput saturation and increased packet loss under higher UDP traffic loads.