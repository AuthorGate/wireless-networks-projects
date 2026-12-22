# Ray-traced hospital ward (Sionna RT) - coverage % (mean ± 95% CI) / mean radius m, promised 90%
H1 = whole run; H2, H3 = after the change.

| Method | Ward in use (doors open) | Doors and fire doors close | Anchor 5 fails |
|---|---|---|---|
| Kalman ellipse | 41.1 ± 0.7 / 7.2 | 29.3 ± 0.8 / 7.1 | 29.1 ± 0.9 / 7.1 |
| Adaptive Kalman (IAE) | 6.1 ± 0.3 / 4.6 | 0.3 ± 0.2 / 4.1 | 0.7 ± 0.3 / 4.8 |
| One-time survey | 88.0 ± 1.3 / 14.1 | 87.4 ± 1.6 / 14.1 | 76.5 ± 1.6 / 14.1 |
| Oracle, 10% truth | 89.2 ± 1.2 / 14.7 | 90.6 ± 1.4 / 15.0 | 88.9 ± 1.2 / 16.8 |
| Oracle (true feedback) | 90.3 ± 0.1 / 14.2 | 91.8 ± 0.1 / 14.7 | 92.0 ± 0.2 / 17.3 |
| Ours | 97.1 ± 0.2 / 19.4 | 96.0 ± 0.3 / 16.8 | 88.5 ± 0.4 / 17.7 |
| Ours-U (plain) | 99.3 ± 0.1 / 19.8 | 98.7 ± 0.2 / 18.1 | 96.1 ± 0.3 / 20.0 |
| Ours-G (geometry) | 98.9 ± 0.1 / 20.7 | 97.7 ± 0.2 / 17.6 | 95.5 ± 0.3 / 19.8 |

Mean snapshot error: H1 7.7 m / 9.4 m (halves); H2 7.7 m before, 9.3 m after.
- Ward in use (doors open): ours 97.1% vs Kalman ellipse 41.1% (paired Wilcoxon p = 7.5e-10)
- Ward in use (doors open): ours 97.1% vs Adaptive Kalman (IAE) 6.1% (paired Wilcoxon p = 7.5e-10)
- Ward in use (doors open): ours 97.1% vs One-time survey 88.0% (paired Wilcoxon p = 1.1e-09)
- Doors and fire doors close: ours 96.0% vs Kalman ellipse 29.3% (paired Wilcoxon p = 7.5e-10)
- Doors and fire doors close: ours 96.0% vs Adaptive Kalman (IAE) 0.3% (paired Wilcoxon p = 7.2e-10)
- Doors and fire doors close: ours 96.0% vs One-time survey 87.4% (paired Wilcoxon p = 1.3e-09)
- Detector: anchor 5 detected in 50/50 runs, median delay 4.0 s; runs with a false alarm: 0/150; runs where a healthy anchor was flagged in H3: 0/50
