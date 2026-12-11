# Mobile IP for Palestinian Commuters: Session Continuity Across Fragmented Networks

Wireless Networks project, An-Najah National University.

- **Student:** Ayham Saadeddin Hamouda Shuqair (12505659)
- **Instructor:** Dr. Jehad M. Hamamreh

**Report PDF:** [Ayham_Shuqair_Mobile_IP_Report.pdf](Ayham_Shuqair_Mobile_IP_Report.pdf) · **LaTeX source:** [report/](report/) (course template) · **Overleaf:** OVERLEAF_LINK_HERE
**Presentation:** [presentation/](presentation/) · **Code:** [code/](code/)

## Summary

Palestinian commuters lose calls and online sessions while travelling in the West Bank: coverage holes where
Palestinian towers are not allowed, switches between the Palestinian and the Israeli network, and checkpoint
Wi-Fi all give the phone a new IP address, which breaks every open session. A Mobile IP home agent hosted in
Palestine keeps one permanent home address for the user and tunnels traffic over UDP, so it works behind the
operators' carrier-grade NAT.

On 400 simulated 45-minute trips, dropped sessions fell from 45 to 0 per trip and interruption from 177 s to 44 s.
In a live emulation on real sockets, voice-packet delivery rose from 48% to 84% with no call restarts.
(Simulation and emulation, not field measurements.)

## Code taken from the `mobile-ip` topic and modified

| Source | Change |
|---|---|
| [Nuulz/android-ip-rotator-adb](https://github.com/Nuulz/android-ip-rotator-adb) (MIT) | IP rotator turned into a mobility monitor that detects IP changes and triggers Mobile IP registration (`code/core/mobility_monitor.py`) |
| [Amey-Thakur/MOBILE-COMMUNICATION-AND-COMPUTING-AND-MOBILE-APPLICATION-DEVELOPMENT-LAB](https://github.com/Amey-Thakur/MOBILE-COMMUNICATION-AND-COMPUTING-AND-MOBILE-APPLICATION-DEVELOPMENT-LAB) | Handover Experiment 4 ported to Python and extended to a West Bank road simulation (`code/sim/palestine_route_sim.py`) |
| New | Mobile IP home agent, mobile node and UDP tunnel (`code/mip/`) |

Details and run commands: [code/README.md](code/README.md).

## Build the report

```
cd report
pdflatex main
bibtex main
pdflatex main
pdflatex main
```
