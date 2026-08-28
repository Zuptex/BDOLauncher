# BDOLauncher

![BDOLauncher](Screenshot.png)

## CPU Affinity Reference

The launcher defaults to affinity mask `5550`, tuned for the **AMD Ryzen 7 9800X3D**.

> **Disclaimer:** These masks have not been tested by this project. CPU layouts and game performance vary by system, BIOS settings, and background workloads. Treat this chart as a starting point and test each setting yourself; set the affinity field to `0` to let Windows decide.

### AMD Ryzen

| CPU | Cores / Threads | Affinity Mask | Cores Enabled |
|---|---|---|---|
| Ryzen 3 1200 | 4c / 4t, 2 CCX | `C` | 2, 3 — may be too few cores to bother |
| Ryzen 5 1400 / 1500X / 2400GE(X) / 2500X / 3400GE(X) | 4c / 8t, 2 CCX | `50` | 4, 6 — try 0, 2, 4, 6 if worse |
| Ryzen 5 1600(X) / 2600(X) | 6c / 12t, 2 CCX | `540` | 6, 8, 10 — try 6, 7, 8, 9, 10, 11 if worse |
| Ryzen 7 1700(X) / 1800(X) / 2700(X) | 8c / 16t, 2 CCX | `5500` | 8, 10, 12, 14 |
| Ryzen 5 3500(X) | 6c / 6t, 2 CCX | — | No change needed |
| Ryzen 5 3600(X) / 5600(X) / 7600(X) | 6c / 12t, 2 CCX | `555` | 0, 2, 4, 6, 8, 10 |
| Ryzen 7 3700(X) / 3800(X) | 8c / 16t, 2 CCX | `5550` | 4, 6, 8, 10, 12, 14 |
| Ryzen 7 5800X / 5800X3D / 7800X / 7800X3D | 8c / 16t, 1 CCX | `5554` | 2, 4, 6, 8, 10, 12, 14 |
| Ryzen 9 3900(X) / 5900X / 7900X | 12c / 24t, 2 CCD | `555000` or `555` | 12, 14, 16, 18, 20, 22 |
| Ryzen 9 7900X3D | 12c / 24t, 2 CCD (X3D cache only CCD1) | `555` | 0, 2, 4, 6, 8, 10 |
| Ryzen 9 3950X / 5950X / 7950X | 16c / 32t, 2 CCD | `5550000` or `5550` | 16, 18, 20, 22, 24, 26 |
| Ryzen 9 7950X3D | 16c / 32t, 2 CCD (X3D cache only CCD1) | `5555` | 0, 2, 4, 6, 8, 10, 12, 14 |

### Intel

| CPU class | Affinity Mask | Cores Enabled |
|---|---|---|
| Pre-12th gen, quad-core, no HT | — | Upgrade if possible |
| Pre-12th gen, 6-core, no HT | — | No change needed |
| Pre-12th gen, 8-core, no HT (e.g. i7-8700K) | `FC` | 2, 3, 4, 5, 6, 7 |
| Pre-12th gen, quad-core, with HT | `AA` | 1, 3, 5, 7 |
| Pre-12th gen, 8-core, with HT | `AAA` | 1, 3, 5, 7, 9, 11 |
| Pre-13th gen, 8+ core, with HT | `AAA0` | 6, 7, 8, 11, 13, 16 |
