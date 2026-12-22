# 95% confidence intervals (coverage %, promised 90%)


## Path tra3

| Method | Normal room | Walls appear | Signals worsen | Anchor breaks |
|---|---|---|---|---|
| Kalman ellipse | 84.5 ± 1.0 | 4.4 ± 0.2 | 6.0 ± 0.4 | 88.0 ± 1.1 |
| One-time survey | 89.0 ± 0.9 | 9.4 ± 0.4 | 10.7 ± 0.5 | 89.6 ± 1.0 |
| Oracle, 10% truth | 90.4 ± 1.2 | 85.3 ± 1.8 | 86.4 ± 1.5 | 91.1 ± 1.3 |
| Oracle | 89.9 ± 0.1 | 91.1 ± 0.2 | 95.3 ± 0.3 | 89.5 ± 0.2 |
| Ours | 93.7 ± 0.2 | 97.5 ± 0.2 | 97.0 ± 0.3 | 94.3 ± 0.4 |

Paired Wilcoxon signed-rank tests, ours vs each baseline (two-sided):

- Walls appear: ours 97.5% vs Kalman ellipse 4.4%, ours higher in 50/50 runs, p = 7.4e-10
- Walls appear: ours 97.5% vs One-time survey 9.4%, ours higher in 50/50 runs, p = 7.4e-10
- Walls appear: ours 97.5% vs Oracle, 10% truth 85.3%, ours higher in 49/50 runs, p = 9.0e-10
- Signals worsen: ours 97.0% vs Kalman ellipse 6.0%, ours higher in 50/50 runs, p = 7.5e-10
- Signals worsen: ours 97.0% vs One-time survey 10.7%, ours higher in 50/50 runs, p = 7.5e-10
- Signals worsen: ours 97.0% vs Oracle, 10% truth 86.4%, ours higher in 49/50 runs, p = 8.0e-10

## Path tra2

| Method | Normal room | Walls appear | Signals worsen | Anchor breaks |
|---|---|---|---|---|
| Kalman ellipse | 79.3 ± 1.7 | 4.1 ± 0.3 | 2.1 ± 0.1 | 85.0 ± 1.8 |
| One-time survey | 86.9 ± 1.1 | 9.5 ± 0.5 | 15.2 ± 1.4 | 88.8 ± 1.1 |
| Oracle, 10% truth | 87.9 ± 1.3 | 62.9 ± 4.1 | 69.3 ± 3.6 | 92.6 ± 1.7 |
| Oracle | 90.2 ± 0.2 | 86.6 ± 0.6 | 86.1 ± 0.8 | 89.5 ± 0.6 |
| Ours | 92.9 ± 0.5 | 99.9 ± 0.1 | 99.7 ± 0.1 | 93.8 ± 0.7 |

Paired Wilcoxon signed-rank tests, ours vs each baseline (two-sided):

- Walls appear: ours 99.9% vs Kalman ellipse 4.1%, ours higher in 50/50 runs, p = 4.8e-10
- Walls appear: ours 99.9% vs One-time survey 9.5%, ours higher in 50/50 runs, p = 6.4e-10
- Walls appear: ours 99.9% vs Oracle, 10% truth 62.9%, ours higher in 50/50 runs, p = 7.5e-10
- Signals worsen: ours 99.7% vs Kalman ellipse 2.1%, ours higher in 50/50 runs, p = 1.5e-10
- Signals worsen: ours 99.7% vs One-time survey 15.2%, ours higher in 50/50 runs, p = 7.3e-10
- Signals worsen: ours 99.7% vs Oracle, 10% truth 69.3%, ours higher in 50/50 runs, p = 7.5e-10
